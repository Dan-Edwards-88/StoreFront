"""
View layer for the stores app.

Contains public storefront pages, cart and checkout operations, vendor
administration actions, authentication helpers, review handling and
password reset flows. Functions are flat (no classes) for
clarity at this project scale.
"""

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils import timezone
from django.core.mail import EmailMessage, EmailMultiAlternatives
from django.template.loader import render_to_string
from django.http import Http404, HttpResponse
from django.urls import reverse
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, OuterRef, Subquery, DateTimeField
from django.db.models import Q
from django.views.decorators.http import require_POST
from .forms import (
    VendorRegistrationForm,
    UserRegistrationForm,
    LoginForm,
    VendorUpgradeForm,
    StoreCreateForm,
    StoreStyleForm,
    ProductForm,
    StoreThemeForm,
    ReviewForm,
    PasswordResetForm,
    PasswordResetConfirmForm,
    RemoveStoreForm,
    XPinForm,
    VendorXSettingsForm,
    VendorXCredentialsForm,
)
from .models import (
    Vendor,
    Store,
    Product,
    Order,
    OrderItem,
    ProductImage,
    StoreTheme,
    Review,
    ResetToken,
    VendorSettings,
)
from . import cart as scart
from .services import tweet, x_oauth

from decimal import Decimal
from datetime import datetime, timedelta
from hashlib import sha1
import secrets
import logging

User = get_user_model()

logger = logging.getLogger(__name__)


def _safe_next(request, candidate: str | None) -> str:
    """Return a safe same-host redirect target or empty string."""
    if candidate and url_has_allowed_host_and_scheme(
        candidate, allowed_hosts={request.get_host()}
    ):
        return candidate
    return ""


def _announce_product_after_commit(product_id: int):
    from stores.models import Product
    from stores.services import tweet

    try:
        p = Product.objects.get(pk=product_id)
        tweet.announce_product(p)
    except Exception as e:
        logger.warning("announce_product failed for %s: %s", product_id, e)


def login_view(request) -> HttpResponse:
    """Authenticate user and redirect to supplied safe 'next' target."""
    # Prefer ?next=…; otherwise fall back to same-host referrer
    next_url = request.GET.get("next") or ""
    if not next_url:
        ref = request.META.get("HTTP_REFERER", "")
        if url_has_allowed_host_and_scheme(
            ref, allowed_hosts={request.get_host()}
        ):
            next_url = ref

    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            user = authenticate(
                request,
                username=form.cleaned_data["username"],
                password=form.cleaned_data["password"],
            )
            if not user:
                form.add_error(None, "Invalid username or password.")
            else:
                login(request, user)

                next_clean = _safe_next(request, form.cleaned_data.get("next"))
                return redirect(next_clean or "stores:home")
    else:
        form = LoginForm(initial={"next": next_url})

    return render(request, "stores/login.html", {"form": form})


def logout_view(request) -> HttpResponse:
    """Log the user out, show a flash, then redirect safely."""
    next_url = request.GET.get("next") or ""
    logout(request)
    messages.info(request, "You've been signed out.")
    return redirect(_safe_next(request, next_url) or "stores:home")


def home(request) -> HttpResponse:
    """Landing page showing recent active stores (or own stores)."""
    # Show a few featured/active stores, always show vendors' own stores
    if request.user.is_authenticated and hasattr(
        request.user, "vendor_profile"
    ):
        stores = (
            Store.objects.filter(
                Q(is_active=True)
                | Q(vendor__id=request.user.vendor_profile.id)
            )
            .filter(
                Q(opening_date__isnull=True)
                | Q(opening_date__lte=timezone.localdate())
            )
            .order_by("-updated_at")[:8]
        )
    else:
        stores = (
            Store.objects.filter(is_active=True)
            .filter(
                Q(opening_date__isnull=True)
                | Q(opening_date__lte=timezone.localdate())
            )
            .order_by("-updated_at")[:8]
        )

    return render(request, "stores/home.html", {"stores": stores})


def register_user(request) -> HttpResponse:
    """Handle basic buyer account registration and auto-login."""
    if request.method == "POST":
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = User.objects.create_user(
                username=form.cleaned_data["username"],
                email=form.cleaned_data["email"],
                password=form.cleaned_data["password1"],
            )

            # Add user to default group
            user.groups.add(Group.objects.get(name="Buyers"))
            messages.success(request, "Registration successful.")
            login(request, user)
            return redirect("stores:home")
    else:
        form = UserRegistrationForm()
    return render(request, "stores/user_register.html", {"form": form})


def store_front(request, slug) -> HttpResponse:
    """Public store page listing products with rating aggregates."""
    # Get the store object first
    res = _get_store_or_redirect(request, slug=slug)
    if isinstance(res, HttpResponse):
        return res
    store = res

    # Display opening information and open date if applicable
    if not store.is_active or (
        store.opening_date and store.opening_date > timezone.localdate()
    ):
        open_string = (
            f"Opens: {store.opening_date:%b %d, %Y}"
            if store.opening_date
            else ""
        )
        messages.warning(
            request, f"{store.name} currently closed. {open_string}"
        )

    # Get all products for this store
    qs = (
        Product.objects.filter(store=store)
        .annotate(
            avg_rating=Avg("reviews__rating"),
            review_count=Count("reviews"),
        )
        .prefetch_related("images")
        .order_by("name")
    )
    products = list(qs)

    # Calculate ratings for each product
    for p in products:
        avg = float(getattr(p, "avg_rating", 0.0) or 0.0)
        cnt = int(getattr(p, "review_count", 0) or 0)
        full = int(avg)
        half = 1 if (avg - full) >= 0.5 and cnt > 0 else 0
        setattr(p, "rating_full", full)
        setattr(p, "rating_half", half)
        setattr(p, "rating_empty", 5 - full - half)

    return render(
        request,
        "stores/store_front.html",
        {
            "store": store,
            "products": products,
            "stars": range(1, 6),
            "cart_count": scart.count_for_store(request, store.id),
        },
    )


def view_cart(request, slug) -> HttpResponse:
    """Render cart contents and subtotal for a specific store."""
    res = _get_store_or_redirect(request, slug=slug)
    if isinstance(res, HttpResponse):
        return res
    store = res
    cart_map = scart.get_cart(request, store.id)
    ids = [int(pid) for pid in cart_map.keys()]
    products = Product.objects.filter(pk__in=ids, store=store)
    rows, subtotal = [], Decimal("0")
    for p in products:
        qty = cart_map.get(str(p.id), 0)
        line = p.price * qty
        subtotal += line
        rows.append({"product": p, "qty": qty, "line_total": line})
    return render(
        request,
        "stores/cart.html",
        {
            "store": store,
            "rows": rows,
            "subtotal": subtotal,
            "cart_count": scart.count_for_store(request, store.id),
        },
    )


def add_to_cart(request, slug, sku) -> HttpResponse:
    """Add one unit of a product to the session cart and redirect."""
    res = _get_store_or_redirect(request, slug=slug)
    if isinstance(res, HttpResponse):
        return res
    store = res
    product = get_object_or_404(Product, store=store, sku=sku.upper())
    if request.method == "POST":
        scart.add_item(request, store.id, product.id, qty=1)
        messages.success(request, f"Added {product.name} to cart.")
    return redirect("stores:view_cart", slug=store.slug)


def set_qty(request, slug, sku) -> HttpResponse:
    """Set or remove a product quantity in the cart (POST)."""
    res = _get_store_or_redirect(request, slug=slug)
    if isinstance(res, HttpResponse):
        return res
    store = res
    product = get_object_or_404(Product, store=store, sku=sku.upper())
    if request.method == "POST":
        qty = int(request.POST.get("qty", "1"))
        scart.set_item(request, store.id, product.id, qty)
    return redirect("stores:view_cart", slug=store.slug)


def remove_from_cart(request, slug, sku) -> HttpResponse:
    """Remove a product from a store cart then redirect to cart view."""
    res = _get_store_or_redirect(request, slug=slug)
    if isinstance(res, HttpResponse):
        return res
    store = res
    product = get_object_or_404(Product, store=store, sku=sku.upper())
    scart.remove_item(request, store.id, product.id)
    return redirect("stores:view_cart", slug=store.slug)


def generate_invoice_email(user, order) -> EmailMultiAlternatives:
    """
    Send an invoice email with a table of purchased items.

    Produces both plain text and HTML (with inline styles) bodies
    for maximum client compatibility.
    """
    subject = f"Invoice #{order.id} from {order.items.first().product.store.name if order.items.exists() else 'StoreFront'}"
    from_email = "invoices@StoreFront.com"

    items_qs = order.items.select_related("product")
    line_items = [
        {
            "name": it.product.name,
            "sku": it.product.sku,
            "qty": it.quantity,
            "unit_price": it.unit_price,
            "line_total": it.unit_price * it.quantity,
        }
        for it in items_qs
    ]

    context = {
        "user": user,
        "order": order,
        "items": line_items,
        "subtotal": order.subtotal,
        "tax": order.tax,
        "total": order.total,
        "placed_at": order.placed_at,
    }

    text_body = render_to_string("stores/emails/invoice.txt", context)
    html_body = render_to_string("stores/emails/invoice.html", context)

    email = EmailMultiAlternatives(
        subject=subject,
        body=text_body,
        from_email=from_email,
        to=[user.email],
    )
    email.attach_alternative(html_body, "text/html")
    email.send()
    return email


@login_required(login_url="stores:login")
@transaction.atomic
def checkout(request, slug) -> HttpResponse:
    """
    Atomic checkout: validate stock, create order/items, send email.
    """
    res = _get_store_or_redirect(request, slug=slug)
    if isinstance(res, HttpResponse):
        return res
    store = res
    cart_map = scart.get_cart(request, store.id)
    if not cart_map:
        return redirect("stores:view_cart", slug=store.slug)

    pids = [int(pid) for pid in cart_map.keys()]
    # lock only this store's products
    products = Product.objects.select_for_update().filter(
        pk__in=pids, store=store
    )

    by_id = {p.id: p for p in products}
    for pid_str, qty in cart_map.items():
        pid = int(pid_str)
        p = by_id.get(pid)
        if not p or qty <= 0 or p.stock < qty:
            messages.warning(request, "Cart changed or insufficient stock.")
            return redirect("stores:view_cart", slug=store.slug)

    order = Order.objects.create(user=request.user)
    items = []
    for pid_str, qty in cart_map.items():
        p = by_id[int(pid_str)]
        items.append(
            OrderItem(order=order, product=p, quantity=qty, unit_price=p.price)
        )
        p.stock -= qty

    OrderItem.objects.bulk_create(items)
    Product.objects.bulk_update(products, ["stock"])

    order.recalc_totals()
    order.status = Order.Status.PAID  # simulate capture
    order.save(update_fields=["status", "subtotal", "tax", "total"])

    # clear only this store's cart
    scart.clear_store(request, store.id)
    generate_invoice_email(request.user, order)

    return render(
        request,
        "stores/checkout_success.html",
        {
            "order": order,
            "store": store,
            "cart_count": scart.count_for_store(request, store.id),
        },
    )


def _is_vendor(user) -> bool:
    """Return True if user belongs to vendor group or has profile."""
    return user.is_authenticated and (
        hasattr(user, "vendor_profile")
        or user.groups.filter(name="Vendors").exists()
    )


def _vendor_get_store_or_redirect(request, slug) -> Store:
    """Return owned store for vendor or raise 404 with message."""
    if not _is_vendor(request.user):
        raise Http404
    store = get_object_or_404(Store, slug=slug)
    if (
        not hasattr(request.user, "vendor_profile")
        or store.vendor.id != request.user.vendor_profile.id
    ):
        messages.warning(request, "Vendor access for this store is required.")
        raise Http404
    return store


def _get_store_or_redirect(request, slug) -> Store | HttpResponse:
    """Return store if accessible; otherwise redirect home with notice."""
    store = get_object_or_404(Store, slug=slug)
    is_owner = False
    if _is_vendor(request.user):
        is_owner = store.vendor.id == request.user.vendor_profile.id
    if not is_owner:
        if not store.is_active:
            messages.warning(request, "This store is not active.")
            return redirect("stores:home")
        if store.opening_date and store.opening_date > timezone.localdate():
            messages.warning(
                request,
                f"This store will open: {store.opening_date:%b %d, %Y}",
            )
            return redirect("stores:home")

    return store


@transaction.atomic
def vendor_register(request) -> HttpResponse:
    """
    Create or upgrade a user to vendor; optional first store create.
    Also allows enabling X and kicking off connection + optional tweet.
    """
    # Already a vendor? send to vendor admin
    if hasattr(request.user, "vendor_profile"):
        messages.info(request, "You already have a vendor account.")
        return redirect("stores:vendor_admin")

    if request.method == "POST":
        form = (
            VendorUpgradeForm(request.POST)
            if request.user.is_authenticated
            else VendorRegistrationForm(request.POST)
        )
        if form.is_valid():
            # Create or reuse user
            if not request.user.is_authenticated:
                user = User.objects.create_user(
                    username=form.cleaned_data["username"],
                    email=form.cleaned_data["email"],
                    password=form.cleaned_data["password1"],
                )
            else:
                user = request.user

            # Assign Vendors group
            vendors_group, _ = Group.objects.get_or_create(name="Vendors")
            user.groups.add(vendors_group)

            # Create Vendor profile
            vendor = Vendor.objects.create(
                owner=user,
                name=form.cleaned_data["vendor_name"],
                contact_email=form.cleaned_data["contact_email"],
                phone_number=form.cleaned_data.get("phone_number", ""),
            )

            # Ensure VendorSettings exists and set toggle
            vs, _ = VendorSettings.objects.get_or_create(user=user)
            if form.cleaned_data.get("x_enable"):
                vs.x_enabled = True
                vs.save(update_fields=["x_enabled"])

            # Optionally create first Store
            created_store = None
            if form.cleaned_data.get("create_store"):
                created_store = Store.objects.create(
                    vendor=vendor,
                    name=form.cleaned_data["store_name"].strip(),
                    description="",
                    is_active=True,
                )

            # Auth UX
            if user.is_authenticated:
                messages.success(
                    request, "Your account has been upgraded to a vendor."
                )
            else:
                login(request, user)
                messages.success(
                    request, "Welcome! Your vendor account is ready."
                )

            # If they want to connect X now, bounce to connect view with optional post intent
            if form.cleaned_data.get("x_connect_now"):
                if created_store and form.cleaned_data.get(
                    "x_post_first_store"
                ):
                    # Remember which store to tweet right after PIN verification
                    request.session["x_post_store_id"] = created_store.id
                return redirect("stores:vendor_x_connect")

            # Otherwise land on vendor admin as before
            return redirect("stores:vendor_admin")
    else:
        form = (
            VendorRegistrationForm()
            if not request.user.is_authenticated
            else VendorUpgradeForm()
        )

    return render(request, "stores/vendor_register.html", {"form": form})


def _clear_x_request_tokens(session):
    session.pop(x_oauth.X_REQUEST_TOKEN_SESSION_KEY, None)
    session.pop(x_oauth.X_REQUEST_TOKEN_SECRET_SESSION_KEY, None)


@login_required
def vendor_x_settings(request):
    vs, _ = VendorSettings.objects.get_or_create(user=request.user)
    action = request.POST.get("action") if request.method == "POST" else None
    auth_url = None
    pin_form = XPinForm()

    # Default unbound forms for GET / fallthrough
    settings_form = VendorXSettingsForm(instance=vs)
    creds_form = VendorXCredentialsForm()  # write-only, never prefilled

    if request.method == "POST":
        # SETTINGS SAVE or CONNECT posts the settings form
        if action in {"save_settings", "start_connect"}:
            settings_form = VendorXSettingsForm(request.POST, instance=vs)
            if settings_form.is_valid():
                settings_form.save()
                if action == "save_settings":
                    messages.success(request, "Settings saved.")
                    return redirect("stores:vendor_x_settings")
                # start_connect path continues below
            else:
                # invalid settings > fall through to render errors
                action = None  # stop further processing

        # CREDENTIALS SAVE posts the credentials form
        if action == "save_credentials":
            creds_form = VendorXCredentialsForm(request.POST, instance=vs)
            if creds_form.is_valid():
                creds_form.save()
                messages.success(request, "API credentials saved.")
                return redirect("stores:vendor_x_settings")
            else:
                action = None

        # DELETE CREDS
        if action == "delete_credentials":
            vs.x_consumer_key = ""
            vs.x_consumer_secret = ""
            vs.save(update_fields=["x_consumer_key", "x_consumer_secret"])
            messages.success(request, "API credentials deleted.")
            return redirect("stores:vendor_x_settings")

        # CONNECT FLOW
        if action == "start_connect":
            # At this point settings (incl. x_use_vendor_app) are saved.
            try:
                # If using vendor app but creds missing, block with a friendly message.
                if vs.x_use_vendor_app and not (
                    vs.x_consumer_key and vs.x_consumer_secret
                ):
                    messages.error(
                        request,
                        "Add your consumer key/secret before connecting.",
                    )
                else:
                    auth_url = x_oauth.start_pin_flow(request, vs)
                    messages.info(
                        request, "Authorize in X, then paste the PIN below."
                    )
            except Exception as e:
                messages.error(request, f"Failed to start X auth: {e}")

        if action == "verify_pin":
            pin_form = XPinForm(request.POST)
            if pin_form.is_valid():
                try:
                    token, secret, handle = x_oauth.complete_pin_flow(
                        request, vs, pin_form.cleaned_data["pin"]
                    )
                except Exception as e:
                    messages.error(request, f"Failed to complete X auth: {e}")
                else:
                    vs.x_access_token = token
                    vs.x_access_token_secret = secret
                    if not vs.x_enabled:
                        vs.x_enabled = True
                    vs.save(
                        update_fields=[
                            "x_access_token",
                            "x_access_token_secret",
                            "x_enabled",
                        ]
                    )
                    vs.mark_connected(handle=handle or vs.x_handle)
                    messages.success(
                        request,
                        f"Connected to X as @{vs.x_handle or 'your account'}",
                    )
                    return redirect("stores:vendor_x_settings")

        if action == "cancel_connect":
            _clear_x_request_tokens(request.session)
            messages.info(request, "Cancelled X authorization flow.")
            return redirect("stores:vendor_x_settings")

        if action == "disconnect":
            vs.x_access_token = ""
            vs.x_access_token_secret = ""
            vs.x_handle = ""
            vs.x_connected_at = None
            vs.save(
                update_fields=[
                    "x_access_token",
                    "x_access_token_secret",
                    "x_handle",
                    "x_connected_at",
                ]
            )
            _clear_x_request_tokens(request.session)
            messages.success(request, "Disconnected from X.")
            return redirect("stores:vendor_x_settings")

    context = {
        "form": settings_form,
        "creds_form": creds_form,
        "pin_form": pin_form,
        "auth_url": auth_url,
        "connected": vs.is_connected(),
        "handle": vs.x_handle,
        "connected_at": vs.x_connected_at,
        "has_vendor_credentials": bool(
            vs.x_consumer_key and vs.x_consumer_secret
        ),
    }
    return render(request, "stores/vendor/vendor_x_settings.html", context)


@login_required
@require_POST
def vendor_x_credentials_delete(request):
    settings_obj, _ = VendorSettings.objects.get_or_create(user=request.user)
    settings_obj.x_consumer_key = ""
    settings_obj.x_consumer_secret = ""
    settings_obj.x_use_vendor_app = False
    settings_obj.save(
        update_fields=[
            "x_consumer_key",
            "x_consumer_secret",
            "x_use_vendor_app",
        ]
    )
    messages.success(request, "X API credentials deleted.")
    return redirect("stores:vendor_x_settings")


@login_required(login_url="stores:login")
def vendor_create_store(request) -> HttpResponse:
    """Allow an authenticated vendor to create a new store."""
    if not _is_vendor(request.user):
        messages.info(request, "Become a vendor to create a store.")
        return redirect("stores:vendor_register")

    if request.method == "POST":
        form = StoreCreateForm(request.POST, request.FILES)
        if form.is_valid():
            store = form.save(commit=False)
            store.vendor = request.user.vendor_profile
            store.save()
            tweet.announce_store(store)
            messages.success(request, f"Store “{store.name}” created.")
            return redirect("stores:vendor_store_admin", slug=store.slug)
        else:
            messages.warning(request, "Please fix the errors below.")
    else:
        form = StoreCreateForm(initial={"is_active": True})

    return render(
        request, "stores/vendor/vendor_create_store.html", {"form": form}
    )


@login_required(login_url="stores:login")
def vendor_admin(request) -> HttpResponse:
    """Vendor dashboard listing owned stores."""
    if not _is_vendor(request.user):
        messages.info(request, "Upgrade to a vendor to access the admin area.")
        return redirect("stores:vendor_register")
    # list owned stores
    stores = Store.objects.filter(vendor=request.user.vendor_profile).order_by(
        "name"
    )
    return render(request, "stores/vendor/admin_home.html", {"stores": stores})


@login_required(login_url="stores:login")
def vendor_store_admin(request, slug) -> HttpResponse:
    """Multi-tab vendor page for store settings, theme, products, orders."""
    store = _vendor_get_store_or_redirect(request, slug)
    theme, _ = StoreTheme.objects.get_or_create(store=store)

    # Which tab should be active?
    active_tab = request.GET.get("tab", "general")

    # Are we editing a product inline?
    edit_id = request.GET.get("edit")
    editing_product = None
    if edit_id:
        try:
            editing_product = Product.objects.get(pk=edit_id, store=store)
            active_tab = "products"
        except Product.DoesNotExist:
            editing_product = None
            messages.warning(
                request,
                "That product was not found or does not belong to this store.",
            )

    # Build forms
    store_form = StoreStyleForm(instance=store)
    theme_form = StoreThemeForm(instance=theme)
    product_form = ProductForm(
        instance=editing_product
    )  # pre-populate when editing
    products = Product.objects.filter(store=store).order_by("name")
    orders = (
        Order.objects.filter(items__product__store=store)
        .select_related("user")
        .prefetch_related("items__product")
        .distinct()
        .order_by("-placed_at")
    )

    if request.method == "POST":
        section = request.POST.get("section")

        # ----------------
        # STORE (General)
        # ----------------
        if section == "store":
            store_form = StoreStyleForm(
                request.POST, request.FILES, instance=store
            )
            if store_form.is_valid():
                store = store_form.save()

                # Handle logo / banner whether or not fields are in the form
                # (Dropzones post them with these names)
                updated_fields = []
                if request.FILES.get("logo"):
                    store.logo = request.FILES["logo"]
                    updated_fields.append("logo")
                if request.FILES.get("banner_image"):
                    store.banner_image = request.FILES["banner_image"]
                    updated_fields.append("banner_image")
                if updated_fields:
                    store.save(update_fields=updated_fields)

                if updated_fields:
                    messages.success(
                        request, "Store settings saved. Media updated."
                    )
                else:
                    messages.success(request, "Store settings saved.")

                return redirect(
                    f"{reverse('stores:vendor_store_admin', args=[store.slug])}?tab=general"
                )
            else:
                messages.error(
                    request, "Please correct errors in the store form."
                )
                active_tab = "general"

        # Toggle store status
        elif section == "store_status":
            make_active = request.POST.get("active") == "1"
            store.is_active = make_active
            store.save(update_fields=["is_active"])
            messages.info(
                request,
                f"Store {'activated' if make_active else 'deactivated'}.",
            )
            next_url = request.POST.get("next")
            if next_url:
                return redirect(next_url)
            return redirect(
                f"{reverse('stores:vendor_store_admin', args=[store.slug])}?tab=general"
            )

        # -------------
        # THEME
        # -------------
        elif section == "theme":
            theme_form = StoreThemeForm(
                request.POST, request.FILES, instance=theme
            )
            if theme_form.is_valid():
                theme_form.save()
                messages.success(request, "Theme saved.")
                return redirect(
                    f"{reverse('stores:vendor_store_admin', args=[store.slug])}?tab=theme"
                )
            else:
                messages.error(
                    request, "Please correct errors in the theme form."
                )
                active_tab = "theme"

        # ---------------------------------------
        # PRODUCTS create or update
        # ---------------------------------------
        elif section == "product_save":
            pid = request.POST.get("product_id")
            instance = (
                get_object_or_404(Product, pk=pid, store=store)
                if pid
                else None
            )

            product_form = ProductForm(
                request.POST or None,
                request.FILES or None,
                instance=instance,
                store=store,  # <-- lets clean_sku enforce per-store uniqueness
            )

            if product_form.is_valid():
                with transaction.atomic():
                    p = product_form.save(commit=False)
                    if instance is None:
                        p.store = store

                    try:
                        p.save()
                    except IntegrityError:
                        product_form.add_error(
                            "sku",
                            "A product with this SKU already exists in this store.",
                        )
                        active_tab = "products"
                    else:
                        # ---- deletions of existing images ----
                        delete_ids_raw = (
                            request.POST.get("delete_image_ids") or ""
                        ).strip()
                        if delete_ids_raw:
                            delete_ids = [
                                i
                                for i in delete_ids_raw.split(",")
                                if i.isdigit()
                            ]
                            if delete_ids:
                                ProductImage.objects.filter(
                                    product=p, id__in=delete_ids
                                ).delete()

                        # ---- create new images (keep order) ----
                        new_images_instances = []
                        for f in product_form.cleaned_data.get("images", []):
                            new_images_instances.append(
                                ProductImage.objects.create(
                                    product=p, image=f, is_primary=False
                                )
                            )

                        # ---- set primary image based on user choice ----
                        primary_chosen = (
                            request.POST.get("primary_image") or ""
                        ).strip()
                        ProductImage.objects.filter(
                            product=p, is_primary=True
                        ).update(is_primary=False)
                        primary_set = False
                        if primary_chosen.startswith("__new_"):
                            # pattern __new_<index>
                            try:
                                idx = int(primary_chosen.rsplit("_", 1)[1])
                                if 0 <= idx < len(new_images_instances):
                                    new_images_instances[idx].is_primary = True
                                    new_images_instances[idx].save(
                                        update_fields=["is_primary"]
                                    )
                                    primary_set = True
                            except (ValueError, IndexError):
                                pass
                        elif primary_chosen.isdigit():
                            updated = ProductImage.objects.filter(
                                product=p, pk=int(primary_chosen)
                            ).update(is_primary=True)
                            primary_set = updated > 0

                        # Fallback: ensure some primary if any images remain
                        if not primary_set:
                            first_img = (
                                ProductImage.objects.filter(product=p)
                                .order_by("pk")
                                .first()
                            )
                            if first_img and not first_img.is_primary:
                                first_img.is_primary = True
                                first_img.save(update_fields=["is_primary"])

                        # ---- announce AFTER COMMIT (so image file definitely exists) ----
                        if pid is None:
                            transaction.on_commit(
                                lambda pk=p.pk: _announce_product_after_commit(
                                    pk
                                )
                            )

                        messages.success(
                            request,
                            f"Product “{p.name}” {'updated' if pid else 'created'}.",
                        )
                        # Optional: if you want a message about tweeting, make it non-committal:
                        # if pid is None: messages.info(request, "We’ll announce this on X (if enabled).")

                        return redirect(
                            f"{reverse('stores:vendor_store_admin', args=[store.slug])}?tab=products"
                        )
            else:
                messages.warning(
                    request, "Please fix errors in the product form."
                )
                active_tab = "products"

        # Quick toggle
        elif section == "product_toggle":
            pid = request.POST.get("product_id")
            p = get_object_or_404(Product, pk=pid, store=store)
            p.is_active = not p.is_active
            p.save(update_fields=["is_active"])
            messages.info(
                request,
                f"Product “{p.name}” {'activated' if p.is_active else 'deactivated'}.",
            )
            return redirect(
                f"{reverse('stores:vendor_store_admin', args=[store.slug])}?tab=products"
            )

        # Delete
        elif section == "product_delete":
            pid = request.POST.get("product_id")
            p = get_object_or_404(Product, pk=pid, store=store)
            p.delete()
            messages.success(request, "Product deleted.")
            return redirect(
                f"{reverse('stores:vendor_store_admin', args=[store.slug])}?tab=products"
            )

        # -------------
        # ORDERS
        # -------------
        elif section == "order_mark_shipped":
            oid = request.POST.get("order_id")
            order = get_object_or_404(Order, pk=oid)
            # ensure the order belongs to this store
            if not Order.objects.filter(
                pk=oid, items__product__store=store
            ).exists():
                messages.warning(
                    request, "That order does not belong to this store."
                )
            else:
                order.status = Order.Status.SHIPPED
                order.save(update_fields=["status"])
                messages.success(
                    request, f"Order #{order.pk} marked as shipped."
                )
            return redirect(
                f"{reverse('stores:vendor_store_admin', args=[store.slug])}?tab=orders"
            )

    return render(
        request,
        "stores/vendor/vendor_admin.html",
        {
            "store": store,
            "store_form": store_form,
            "theme_form": theme_form,
            "product_form": product_form,
            "products": products,
            "orders": orders,
            "active_tab": active_tab,
            "editing_product": editing_product,  # use in template to switch button text, etc.
        },
    )


@login_required(login_url="stores:login")
def vendor_remove_store(request, slug) -> HttpResponse:
    """Confirm and delete a store owned by the current vendor."""
    store = _vendor_get_store_or_redirect(request, slug)
    if request.method == "POST":
        form = RemoveStoreForm(request.POST, store=store)
        if form.is_valid():
            store.delete()
            messages.success(request, "Store removed.")
            return redirect("stores:home")
        else:
            return render(
                request,
                "stores/vendor/vendor_remove_store.html",
                {
                    "store": store,
                    "form": form,
                },
            )
    else:
        form = RemoveStoreForm(store=store)
    return render(
        request,
        "stores/vendor/vendor_remove_store.html",
        {"store": store, "form": form},
    )


@login_required(login_url="stores:login")
@transaction.atomic
def vendor_product_edit(request, slug, pk) -> HttpResponse:
    """Edit a single product and append newly uploaded images."""
    store = _vendor_get_store_or_redirect(request, slug)
    product = get_object_or_404(Product, pk=pk, store=store)
    if request.method == "POST":
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            try:
                form.save()
            except IntegrityError:
                messages.warning(
                    request,
                    "A product with this SKU already exists in this store.",
                )
                return redirect(
                    "stores:vendor_product_edit",
                    slug=store.slug,
                    pk=product.pk,
                )
            else:
                # new uploads
                for f in form.cleaned_data.get("images", []):
                    ProductImage.objects.create(product=product, image=f)
                messages.success(request, "Product updated.")
                return redirect(
                    "stores:vendor_product_edit",
                    slug=store.slug,
                    pk=product.pk,
                )
    else:
        form = ProductForm(instance=product)
    return render(
        request,
        "stores/vendor/product_form.html",
        {
            "store": store,
            "form": form,
            "product": product,
        },
    )


@login_required(login_url="stores:login")
@transaction.atomic
def vendor_product_image_delete(request, slug, pk, image_id) -> HttpResponse:
    """Delete a product image; if primary, promote next available."""
    store = _vendor_get_store_or_redirect(request, slug)
    product = get_object_or_404(Product, pk=pk, store=store)
    img = get_object_or_404(ProductImage, pk=image_id, product=product)

    if request.method == "POST":
        was_primary = img.is_primary
        img.delete()

        # If we removed the primary, promote the next one (if any)
        if was_primary:
            nxt = (
                ProductImage.objects.filter(product=product)
                .order_by("id")
                .first()
            )
            if nxt:
                nxt.is_primary = True
                nxt.save(update_fields=["is_primary"])

        messages.success(request, "Image removed.")
    return redirect(
        f"{reverse('stores:vendor_store_admin', args=[store.slug])}?tab=products&edit={product.pk}"
    )


def product_detail(request, slug, sku) -> HttpResponse:
    """
    Public product page with reviews, rating aggregates, review form.
    """
    res = _get_store_or_redirect(request, slug=slug)
    if isinstance(res, HttpResponse):
        return res
    store = res

    product = get_object_or_404(
        Product, store=store, sku=sku.upper(), is_active=True
    )

    # Images (keeps your ordering)
    images = list(ProductImage.objects.filter(product=product))

    # Aggregate rating
    agg = Review.objects.filter(product=product).aggregate(
        avg=Avg("rating"), count=Count("id")
    )
    avg_rating = float(agg["avg"] or 0.0)
    review_count = int(agg["count"] or 0)

    # Compute full/half/empty for the average stars
    full = int(avg_rating)  # floor for positive values
    half = 1 if (avg_rating - full) >= 0.5 and review_count > 0 else 0
    empty = 5 - full - half

    # Annotate each review with the user's last purchase date for THIS product
    last_purchase_subq = (
        OrderItem.objects.filter(
            product=product,
            order__user=OuterRef("user"),
            order__status__in=[
                Order.Status.PAID,
                Order.Status.SHIPPED,
                Order.Status.COMPLETED,
            ],
        )
        .order_by("-order__placed_at")
        .values("order__placed_at")[:1]
    )
    reviews = (
        Review.objects.filter(product=product)
        .select_related("user")
        .annotate(
            last_purchased_at=Subquery(
                last_purchase_subq, output_field=DateTimeField()
            )
        )
        .order_by("-created_at")
    )

    # Has this user already reviewed?
    existing_review = None
    if request.user.is_authenticated:
        existing_review = Review.objects.filter(
            product=product, user=request.user
        ).first()

    show_edit = request.GET.get("edit") == "1" and existing_review is not None

    # Review form: create/update on POST (one review per user)
    form = None
    if request.method == "POST":
        if not request.user.is_authenticated:
            return redirect(f"{reverse('stores:login')}?next={request.path}")
        form = ReviewForm(request.POST)
        if form.is_valid():
            rating = int(form.cleaned_data["rating"])
            comment = form.cleaned_data["comment"]
            obj, created = Review.objects.get_or_create(
                product=product,
                user=request.user,
                defaults={"rating": rating, "comment": comment},
            )
            if not created:
                obj.rating = rating
                obj.comment = comment
            obj.save()
            messages.success(request, "Your review has been saved.")
            return redirect(
                "stores:product_detail", slug=store.slug, sku=product.sku
            )
    else:
        # Only build a form when we need to show it
        if request.user.is_authenticated and show_edit and existing_review:
            form = ReviewForm(
                initial={
                    "rating": existing_review.rating,
                    "comment": existing_review.comment,
                }
            )
        elif request.user.is_authenticated and not existing_review:
            form = ReviewForm()

    # helper for stars rendering in template
    stars = range(1, 6)

    return render(
        request,
        "stores/product_detail.html",
        {
            "store": store,
            "product": product,
            "images": images,
            "avg_rating": avg_rating,
            "review_count": review_count,
            "rating_full": full,
            "rating_half": half,
            "rating_empty": empty,
            "reviews": reviews,
            "existing_review": existing_review,
            "show_edit": show_edit,
            "form": form,
            "stars": stars,
        },
    )


def build_email(user, reset_url) -> EmailMessage:
    """Construct password reset EmailMessage (not yet sent)."""
    subject = "Password Reset Requested"
    user_email = user.email
    domain_email = "password_reset@StoreFront.com"
    body = (
        f"Hi {user.username},\n\nYou requested a password reset. "
        f"Click the link below to reset your password:\n{reset_url}"
        "\n\nIf you didn't request this, please ignore this email."
    )
    email = EmailMessage(
        subject, body, from_email=domain_email, to=[user_email]
    )
    return email


def generate_reset_url(user) -> str:
    """Create a one-time reset token and return absolute reset URL."""
    domain = "http://127.0.0.1:8000"
    token = str(secrets.token_urlsafe(16))
    expiry_date = datetime.now() + timedelta(
        minutes=20
    )  # Token valid for 20 minutes
    reset_token = ResetToken.objects.create(
        user=user,
        token=sha1(token.encode()).hexdigest(),
        expiry_date=expiry_date,
    )
    reset_token.save()
    url = f"{domain}/reset_password/{token}/"
    return url


def send_password_request(request) -> HttpResponse:
    """
    Accept email, create reset token, send reset link if user exists.
    """
    if request.method == "POST":
        form = PasswordResetForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data.get("email")
            user = User.objects.filter(email=email).first()
            if user:
                reset_url = generate_reset_url(user)
                email_obj = build_email(user, reset_url)
            email_obj.send()
            messages.success(request, "Password reset email has been sent.")
    else:
        form = PasswordResetForm()
    return render(request, "stores/password_reset.html", {"form": form})


def reset_user_password(request, token) -> HttpResponse:
    """Validate reset token then update password or show form/errors."""
    token_hash = sha1(token.encode()).hexdigest()
    try:
        user_token = ResetToken.objects.get(token=token_hash)
        if user_token.expiry_date.replace(tzinfo=None) < datetime.now():
            messages.error(request, "Token has expired.")
            user_token.delete()
            return redirect("stores:login")
    except (ResetToken.DoesNotExist, ValueError):
        messages.error(request, "Invalid token.")
        return redirect("stores:login")

    if request.method == "POST":
        form = PasswordResetConfirmForm(request.POST)
        if form.is_valid():
            password = form.cleaned_data.get("password")
            password_confirm = form.cleaned_data.get("password_confirm")
            if password != password_confirm:
                messages.error(request, "Passwords do not match.")
                return render(
                    request,
                    "stores/password_reset_confirm.html",
                    {"token": token},
                )
        user = user_token.user
        user.set_password(password)
        user.save()
        user_token.delete()
        messages.success(
            request, "Password has been reset. You can now log in."
        )
        return redirect("stores:login")

    else:
        form = PasswordResetForm()
    # GET: Show password entry form
    return render(
        request, "stores/password_reset_confirm.html", {"token": token}
    )
