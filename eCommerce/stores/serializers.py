"""Serializers for store, product and review API responses.

Keep fields explicit for clarity. Product create injects store via context.
Dates are rendered in local time and formatted for display.
"""

from rest_framework import serializers
from .models import Store, Product, Review
from django.utils.timezone import localtime


class StoreSerializer(serializers.ModelSerializer):
    vendor_name = serializers.CharField(source="vendor.name", read_only=True)

    class Meta:
        model = Store
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "opening_date",
            "is_active",
            "vendor_id",
            "vendor_name",
        ]
        read_only_fields = ["id", "vendor_id", "vendor_name"]


class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "description",
            "price",
            "stock",
            "sku",
            "is_active",
        ]
        read_only_fields = ["id"]

    def create(self, validated_data):
        """Create a product bound to the context store."""
        store = self.context["store"]
        return Product.objects.create(store=store, **validated_data)


class ReviewSerializer(serializers.ModelSerializer):
    author = serializers.SerializerMethodField()
    created_at = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = ["rating", "comment", "verified", "created_at", "author"]

    def get_author(self, obj):
        u = getattr(obj, "user", None)
        if not u or getattr(u, "is_anonymous", False):
            return "Anonymous"
        return u.get_full_name() or u.get_username()

    def get_created_at(self, obj):
        dt = localtime(obj.created_at)
        return dt.strftime("%d %b %Y %I:%M %p")
