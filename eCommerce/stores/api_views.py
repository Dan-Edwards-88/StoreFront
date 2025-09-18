"""Read and write API endpoints for vendor stores, products and reviews.

All endpoints return JSON. Auth is required for creates. Simple helper
guards vendor ownership on product create. Silent best effort tweet hooks.
"""

from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.contrib.auth import get_user_model
from rest_framework import status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from .models import Store, Product, Review
from .serializers import StoreSerializer, ProductSerializer, ReviewSerializer
from .services.tweet import announce_store, announce_product

User = get_user_model()


def _owns_store(user, store: Store) -> bool:
    """Return True if the user owns the store"""
    vendor = getattr(store, "vendor", None)
    owner_id = getattr(vendor, "owner_id", None) if vendor else None
    return user.is_authenticated and owner_id == user.id


# read: vendor to stores list
@api_view(["GET"])
def api_vendor_stores(request, vendor_name):
    """Return all stores owned by the named vendor ordered by name."""
    qs = Store.objects.filter(vendor__name=vendor_name).order_by("name")
    return Response(StoreSerializer(qs, many=True).data)


# read: store to products list
@api_view(["GET"])
def api_store_products(request, store_slug):
    """Return products for a store ordered by name."""
    store = get_object_or_404(Store, slug=store_slug)
    products = Product.objects.filter(store=store).order_by("name")
    return Response(ProductSerializer(products, many=True).data)


# read: product to reviews list
@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def api_product_reviews(request, store_slug, sku):
    """Return newest first reviews for a product."""
    product = get_object_or_404(
        Product.objects.select_related("store"),
        store__slug=store_slug,
        sku=sku,
    )
    reviews = (
        Review.objects.filter(product=product)
        .select_related("user")
        .order_by("-created_at")
    )
    return Response(ReviewSerializer(reviews, many=True).data)


# create: store (auth required)
@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def api_create_store(request):
    """Create a store for the logged in vendor and tweet if enabled."""
    data = request.data.copy()
    data["vendor_id"] = request.user.id
    serializer = StoreSerializer(data=data)
    if serializer.is_valid():
        store = serializer.save(vendor_id=request.user.id)
        try:  # best effort tweet hook
            announce_store(store)
        except Exception:  # silent fail
            pass
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# create: product (must own store)
@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def api_create_product(request, store_slug):
    """Create a product in an owned store and announce if enabled."""
    store = get_object_or_404(Store, slug=store_slug)
    if not _owns_store(request.user, store):
        return Response({"detail": "You do not own this store."}, status=403)
    serializer = ProductSerializer(
        data=request.data, context={"request": request, "store": store}
    )
    serializer.is_valid(raise_exception=True)
    try:
        with transaction.atomic():
            product = serializer.save()
    except IntegrityError:
        return Response(
            {"detail": "Product with this SKU already exists in store."},
            status=400,
        )
    try:  # best effort tweet hook
        announce_product(product)
    except Exception:
        pass
    data = ProductSerializer(product, context={"store": store}).data
    return Response(data, status=201)
