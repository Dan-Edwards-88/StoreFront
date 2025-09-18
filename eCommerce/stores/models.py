"""Database models for vendors, stores, products, orders, reviews and theme.

Focus areas:
* Slug uniqueness plus reserved names for stores
* Automatic theme creation on new store
* Product SKU uniqueness per store and non negative checks
* Verified review flag from shipped/completed orders
* Compact theming model with palette and typography fields
"""

from django.conf import settings
from django.core.validators import (
    MinValueValidator,
    RegexValidator,
    MaxValueValidator,
)
from django.db import models
from django.db.models import Q
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.text import slugify
from django.db.models.signals import post_save
from django.dispatch import receiver
from django_cryptography.fields import encrypt

from .storage import OverwriteStorage

from decimal import Decimal
import uuid
from pathlib import Path
from PIL import Image


def _ext(filename: str) -> str:
    """Lowercase extension including leading dot ('' if missing)."""
    return (Path(filename).suffix or "").lower()


# Reserved store names (protected from registration and slug clashes)
RESERVED = {
    "admin",
    "login",
    "logout",
    "signup",
    "static",
    "media",
    "api",
    "cart",
    "checkout",
}


def validate_store_name(value: str) -> None:
    """Raise if a name (or slug) is reserved."""
    if value.lower() in RESERVED:
        raise ValidationError(
            "This store name is reserved. Please choose another."
        )


def store_logo_upload_to(instance, filename: str) -> str:
    """Store logo path (always logo.png under the store slug)."""
    slug = (
        instance.slug or slugify(getattr(instance, "name", "") or "store")
    ).lower()
    return f"{slug}/logo.png"


def theme_banner_upload_to(instance, filename: str) -> str:
    """
    Banner path under store slug - keep original ext when possible.
    """
    slug = instance.store.slug
    return f"{slug}/banner{_ext(filename) or '.jpg'}"


def product_image_upload_to(instance, filename: str) -> str:
    """Product image: keeps store/sku grouping + short random prefix."""
    slug = instance.product.store.slug
    sku = instance.product.sku
    stem = slugify(Path(filename).stem)[:40]
    file_path = (
        f"{slug}/products/{sku}/{uuid.uuid4().hex[:8]}-"
        f"{stem}{_ext(filename) or '.jpg'}"
    )
    return file_path


phone_validator = RegexValidator(
    r"^[0-9 +()-]{6,20}$", "Enter a valid phone number."
)


#! Store, vendor and product models
class Vendor(models.Model):
    """Vendor profile (1:1 with user)."""

    id = models.AutoField(primary_key=True)
    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="vendor_profile",
    )
    name = models.CharField(max_length=255, unique=True)
    contact_email = models.EmailField(unique=True)
    phone_number = models.CharField(
        max_length=20, validators=[phone_validator]
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class StoreQuerySet(models.QuerySet):
    def opened(self):  # Active and past opening date (or none)
        today = timezone.localdate()
        return self.filter(is_active=True).filter(
            Q(opening_date__isnull=True) | Q(opening_date__lte=today)
        )


class Store(models.Model):
    """Store owned by a vendor with optional opening date and banner."""

    id = models.AutoField(primary_key=True)
    vendor = models.ForeignKey(
        "Vendor", on_delete=models.CASCADE, related_name="stores"
    )
    name = models.CharField(max_length=255, unique=True)
    slug = models.SlugField(max_length=255, unique=True, blank=True)

    description = models.TextField(blank=True)
    opening_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = StoreQuerySet.as_manager()

    @property
    def is_open_now(self) -> bool:
        """Return True if active and open date reached (or absent)."""
        if not self.is_active:
            return False
        return (self.opening_date is None) or (
            self.opening_date <= timezone.localdate()
        )

    logo = models.ImageField(
        upload_to=store_logo_upload_to,
        storage=OverwriteStorage(),
        blank=True,
        null=True,
    )

    # Banner + extras
    banner_image = models.ImageField(
        upload_to="banner/", blank=True, null=True
    )
    banner_title = models.CharField(max_length=120, blank=True, default="")
    banner_subtitle = models.CharField(max_length=200, blank=True, default="")

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        # Ensure slug before save so upload_to has stable value
        if not self.slug and self.name:
            base = slugify(self.name)
            slug = base
            i = 2
            while Store.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{i}"
                i += 1
            self.slug = slug

        # Detect if logo path unchanged
        old_logo_path = None
        if self.pk:
            try:
                old = Store.objects.get(pk=self.pk)
                if (
                    old.logo
                    and self.logo
                    and getattr(self.logo, "name", None)
                    == getattr(old.logo, "name", None)
                ):
                    # same name will be overwritten
                    old_logo_path = old.logo.path
            except Store.DoesNotExist:
                pass

        super().save(*args, **kwargs)

        # Resize + keep transparency (skip SVG)
        if self.logo and not self.logo.name.lower().endswith(".svg"):
            try:
                path = Path(self.logo.path)
                with Image.open(path) as im:
                    # Always work in RGBA to keep alpha
                    if im.mode != "RGBA":
                        im = im.convert("RGBA")

                    # Constrain height to 30px (keep aspect)
                    if im.height > 30:
                        ratio = 30 / float(im.height)
                        new_size = (max(1, int(im.width * ratio)), 30)
                        im = im.resize(new_size, Image.Resampling.LANCZOS)

                    # Always save as PNG (alpha-safe) to the same path
                    # Since upload_to forced logo.png, path has .png
                    im.save(
                        path, format="PNG", optimize=True, compress_level=6
                    )
            except Exception:
                # Never block save if Pillow fails
                pass

        # Touch updated_at to help browsers refetch logo after overwrite
        if self.logo and old_logo_path:
            Store.objects.filter(pk=self.pk).update(updated_at=timezone.now())

    def clean(self):
        super().clean()
        # Case-insensitive uniqueness for name
        qs = Store.objects.filter(name__iexact=self.name)
        if self.pk:
            qs = qs.exclude(pk=self.pk)
        if qs.exists():
            raise ValidationError(
                {"name": "A store with this name already exists."}
            )

        # Guard reserved slugs
        candidate_slug = (self.slug or slugify(self.name) or "").lower()
        validate_store_name(candidate_slug)

    def __str__(self):
        return f"{self.name} ({self.vendor.name})"


class Product(models.Model):
    """Product belonging to a store (unique SKU per store)."""

    id = models.AutoField(primary_key=True)
    store = models.ForeignKey(
        Store, on_delete=models.CASCADE, related_name="products", db_index=True
    )
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    price = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(0)]
    )
    stock = models.PositiveIntegerField(default=0)
    sku = models.CharField(max_length=64, blank=False)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):  # Normalize SKU
        if self.sku:
            self.sku = self.sku.strip().upper()
        super().save(*args, **kwargs)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["store", "sku"], name="uq_product_store_sku"
            ),
            models.CheckConstraint(
                check=Q(price__gte=0), name="ck_product_price_nonneg"
            ),
            models.CheckConstraint(
                check=Q(stock__gte=0), name="ck_product_stock_nonneg"
            ),
        ]
        indexes = [
            models.Index(fields=["store", "is_active"]),
        ]

    def __str__(self):
        return self.name


class ProductImage(models.Model):
    """Image belonging to product with a single primary allowed."""

    product = models.ForeignKey(
        "Product", on_delete=models.CASCADE, related_name="images"
    )
    image = models.ImageField(upload_to=product_image_upload_to)
    alt = models.CharField(max_length=120, blank=True)
    is_primary = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_primary", "id"]
        constraints = [  # Only one primary image allowed per product
            models.UniqueConstraint(
                fields=["product"],
                condition=Q(is_primary=True),
                name="uq_productimage_primary_per_product",
            )
        ]

    def __str__(self):
        return f"Image for {self.product} ({'primary' if self.is_primary else 'secondary'})"


class VendorSettings(models.Model):
    """Encrypted X API tokens and posting flags per vendor."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="vendor_settings",
    )
    # X (Twitter) connection
    x_enabled = models.BooleanField(default=False)
    x_access_token = encrypt(models.TextField(blank=True))
    x_access_token_secret = encrypt(models.TextField(blank=True))
    x_consumer_key = encrypt(models.TextField(blank=True))
    x_consumer_secret = encrypt(models.TextField(blank=True))
    x_handle = models.CharField(max_length=50, blank=True)
    x_connected_at = models.DateTimeField(null=True, blank=True)
    x_use_vendor_app = models.BooleanField(default=False)

    # Posting prefs
    post_new_store = models.BooleanField(default=True)
    post_new_product = models.BooleanField(default=True)

    def is_connected(self) -> bool:
        return bool(self.x_access_token and self.x_access_token_secret)

    def get_consumer_keys(self) -> tuple[str, str]:
        """
        Prefer vendor-provided keys if x_use_vendor_app is on and keys exist,
        otherwise fall back to platform keys in settings.
        """
        if (
            self.x_use_vendor_app
            and self.x_consumer_key
            and self.x_consumer_secret
        ):
            return self.x_consumer_key, self.x_consumer_secret
        return (
            getattr(settings, "X_CONSUMER_KEY", ""),
            getattr(settings, "X_CONSUMER_SECRET", ""),
        )

    def mark_connected(self, handle: str | None = None):
        self.x_connected_at = timezone.now()
        if handle:
            self.x_handle = handle
        self.save(update_fields=["x_connected_at", "x_handle"])


#! Customer, order and review models
class CustomerProfile(models.Model):
    """Buyer profile extending the auth user."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="customer_profile",
    )
    phone_number = models.CharField(
        max_length=20, blank=True, validators=[phone_validator]
    )

    ### Shipping + postal + billing addresses
    ### to be implemented into GUI at a later date
    shipping_address = models.TextField(blank=True)
    shipping_postcode = models.CharField(max_length=6, blank=True)
    shipping_country = models.CharField(max_length=100, blank=True)

    postal_address = models.TextField(blank=True)
    postal_postcode = models.CharField(max_length=6, blank=True)
    postal_country = models.CharField(max_length=100, blank=True)

    billing_address = models.TextField(blank=True)
    billing_postcode = models.CharField(max_length=6, blank=True)
    billing_country = models.CharField(max_length=100, blank=True)

    def __str__(self):
        return self.user.get_username()


class ResetToken(models.Model):
    """Password reset token with expiry and used flag."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
    )
    token = models.CharField(max_length=255)
    expiry_date = models.DateTimeField()
    used = models.BooleanField(default=False)

    def __str__(self):
        return f"ResetToken for {self.user.get_username()}"


class Order(models.Model):
    """Customer order with status and monetary totals."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        CANCELLED = "cancelled", "Cancelled"
        SHIPPED = "shipped", "Shipped"
        COMPLETED = "completed", "Completed"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.PENDING
    )
    subtotal = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0"),
        validators=[MinValueValidator(0)],
    )
    tax = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0"),
        validators=[MinValueValidator(0)],
    )
    total = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0"),
        validators=[MinValueValidator(0)],
    )
    placed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-placed_at"]
        indexes = [
            models.Index(fields=["status", "placed_at"]),
            models.Index(fields=["user", "placed_at"]),
        ]

    def __str__(self):
        return f"Order #{self.pk} - {self.user}"

    def recalc_totals(self):  # Recompute monetary fields from items
        items = list(self.items.all())  # type: ignore
        self.subtotal = sum(
            ((i.unit_price * i.quantity) for i in items), start=Decimal("0")
        )
        self.tax = Decimal("0")
        self.total = self.subtotal + self.tax
        self.save(update_fields=["subtotal", "tax", "total"])


class OrderItem(models.Model):
    """Line item snapshot of product price and quantity."""

    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, related_name="items"
    )
    product = models.ForeignKey(
        "Product", on_delete=models.PROTECT, related_name="order_items"
    )
    quantity = models.PositiveIntegerField(
        default=1, validators=[MinValueValidator(1)]
    )
    # snapshot the price at time of purchase
    unit_price = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(0)]
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["order", "product"], name="uq_orderitem_order_product"
            ),
        ]

    def __str__(self):
        return f"{self.product} x {self.quantity}"

    def line_total(self):  # Convenience accessor
        return self.unit_price * self.quantity


class Review(models.Model):
    """One review per product per user with auto verified flag."""

    product = models.ForeignKey(
        "Product", on_delete=models.CASCADE, related_name="reviews"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField(blank=True)
    verified = models.BooleanField(
        default=False
    )  # auto-marked on save (see save())
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["product", "user"], name="uq_review_product_user"
            ),
            models.CheckConstraint(
                check=Q(rating__gte=1) & Q(rating__lte=5),
                name="ck_review_rating_1_5",
            ),
        ]

    def __str__(self):
        return f"{self.product} review by {self.user} ({self.rating}/5)"

    def _user_has_received_product(
        self,
    ) -> bool:  # Check shipped/completed orders
        return OrderItem.objects.filter(
            product=self.product,
            order__user=self.user,
            order__status__in=[
                Order.Status.SHIPPED,
                Order.Status.COMPLETED,
            ],
        ).exists()

    def save(self, *args, **kwargs):  # Auto-set verified flag
        self.verified = self._user_has_received_product()
        super().save(*args, **kwargs)


#! Theme model (UI look and feel)
class StoreTheme(models.Model):
    """UI theme palette, fonts, layout and preset per store."""

    color_validator = RegexValidator(r"^#(?:[0-9a-fA-F]{3}){1,2}$")

    class Radius(models.TextChoices):
        NONE = "none", "None"
        SM = "sm", "Small"
        MD = "md", "Medium"
        LG = "lg", "Large"
        XL = "xl", "Extra large"

    class Shadow(models.TextChoices):
        NONE = "none", "None"
        SM = "sm", "Small"
        MD = "md", "Medium"
        LG = "lg", "Large"

    class Container(models.TextChoices):
        MD = "md", "1140px"
        LG = "lg", "1320px"

    class Preset(models.TextChoices):
        MINIMAL = "minimal", "Minimal"
        BOLD = "bold", "Bold"
        PASTEL = "pastel", "Pastel"
        EARTH = "earth", "Earth Tones"
        OCEAN = "ocean", "Ocean"
        FOREST = "forest", "Forest"
        SUNSET = "sunset", "Sunset"
        NEON = "neon", "Neon"

    store = models.OneToOneField(
        "Store", on_delete=models.CASCADE, related_name="theme"
    )

    # Palette (soft defaults)
    color_bg = models.CharField(
        max_length=7, default="#fcfcfe", validators=[color_validator]
    )
    color_surface = models.CharField(
        max_length=7, default="#f5f7fb", validators=[color_validator]
    )
    color_text = models.CharField(
        max_length=7, default="#111827", validators=[color_validator]
    )
    color_muted = models.CharField(
        max_length=7, default="#6b7280", validators=[color_validator]
    )
    color_primary = models.CharField(
        max_length=7, default="#2563eb", validators=[color_validator]
    )
    color_secondary = models.CharField(
        max_length=7, default="#1e40af", validators=[color_validator]
    )

    # Navbar
    nav_bg = models.CharField(
        max_length=7, default="#ffffff", validators=[color_validator]
    )
    nav_text = models.CharField(
        max_length=7, default="#111827", validators=[color_validator]
    )
    show_name_in_navbar = models.BooleanField(default=True)

    # Typography & layout
    font_body = models.CharField(max_length=64, default="Inter")
    font_heading = models.CharField(max_length=64, default="Inter")
    radius = models.CharField(
        max_length=8, choices=Radius.choices, default=Radius.LG
    )
    shadow = models.CharField(
        max_length=8, choices=Shadow.choices, default=Shadow.MD
    )
    container = models.CharField(
        max_length=8, choices=Container.choices, default=Container.LG
    )

    custom_css = models.TextField(blank=True, default="")

    # Preset selector
    preset = models.CharField(
        max_length=32,
        blank=True,
        default=Preset.MINIMAL,
        choices=Preset.choices,
    )

    def __str__(self):  # Display-friendly label
        return f"Theme for {self.store.name}"


# Auto-create a theme with defaults whenever a new store is created.
@receiver(post_save, sender=Store)
def ensure_theme_for_store(
    sender, instance: Store, created: bool, **kwargs
):  # Auto theme on create
    if created:
        StoreTheme.objects.get_or_create(store=instance)
