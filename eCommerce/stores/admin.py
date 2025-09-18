"""Admin registrations for store, product, order and related models.

Focused list displays keep the UI lean. Search fields avoid heavy join
chains. Inline order items allow quick inspection of order contents.
"""

from django.contrib import admin
from .models import (
    Vendor,
    Store,
    Product,
    CustomerProfile,
    Order,
    OrderItem,
    Review,
)


@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "contact_email", "phone_number")
    search_fields = ("name", "owner__username", "contact_email")


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = ("name", "vendor_id", "slug", "is_active", "opening_date")
    list_filter = ("is_active",)
    search_fields = ("name", "vendor__name")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "store", "sku", "price", "stock", "is_active")
    list_filter = ("is_active", "store")
    search_fields = ("name", "sku", "store__name")


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "status", "total", "placed_at")
    list_filter = ("status", "placed_at")
    inlines = [OrderItemInline]


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("product", "user", "rating", "verified", "created_at")
    list_filter = ("verified", "rating")
    search_fields = ("product__name", "user__username")


@admin.register(CustomerProfile)
class CustomerProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "phone_number")
