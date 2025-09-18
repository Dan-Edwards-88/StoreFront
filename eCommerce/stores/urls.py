"""App URL routes.

Vendor workflows, storefront browsing, cart and checkout and auth.
Token password reset has dedicated views.
"""

from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from . import views, api_views

app_name = "stores"

urlpatterns = [
    # public home and auth
    path("", views.home, name="home"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("register/", views.register_user, name="register"),
    path(
        "password/reset/", views.send_password_request, name="reset_password"
    ),
    path(
        "reset_password/<token>/",
        views.reset_user_password,
        name="reset_user_password_confirm",
    ),
    # vendor onboarding and dashboard
    path("vendor/register/", views.vendor_register, name="vendor_register"),
    path("vendor/admin/", views.vendor_admin, name="vendor_admin"),
    path(
        "vendor/admin/new/",
        views.vendor_create_store,
        name="vendor_create_store",
    ),
    path(
        "vendor/admin/<slug:slug>/",
        views.vendor_store_admin,
        name="vendor_store_admin",
    ),
    path(
        "vendor/admin/<slug:slug>/products/<int:pk>/edit/",
        views.vendor_product_edit,
        name="vendor_product_edit",
    ),
    path(
        "vendor/admin/<slug:slug>/products/<int:pk>/images/<int:image_id>/delete/",
        views.vendor_product_image_delete,
        name="vendor_product_image_delete",
    ),
    path(
        "vendor/admin/<slug:slug>/remove/",
        views.vendor_remove_store,
        name="vendor_remove_store",
    ),
    # storefront and product pages
    path("<slug:slug>/", views.store_front, name="store_front"),
    path(
        "<slug:slug>/product/<str:sku>/",
        views.product_detail,
        name="product_detail",
    ),
    # cart and checkout (per store)
    path("<slug:slug>/cart/", views.view_cart, name="view_cart"),
    path("<slug:slug>/cart/set/<str:sku>/", views.set_qty, name="set_qty"),
    path(
        "<slug:slug>/cart/remove/<str:sku>/",
        views.remove_from_cart,
        name="remove_from_cart",
    ),
    path(
        "<slug:slug>/cart/add/<str:sku>/",
        views.add_to_cart,
        name="add_to_cart",
    ),
    path("<slug:slug>/checkout/", views.checkout, name="checkout"),
    # api endpoints
    path(
        "api/vendors/<str:vendor_name>/stores/",
        api_views.api_vendor_stores,
        name="api_vendor_stores",
    ),
    path(
        "api/stores/<slug:store_slug>/products/",
        api_views.api_store_products,
        name="api_store_products",
    ),
    path(
        "api/products/<slug:store_slug>/reviews/<str:sku>/",
        api_views.api_product_reviews,
        name="api_product_reviews",
    ),
    path(
        "api/stores/create/",
        api_views.api_create_store,
        name="api_create_store",
    ),
    path(
        "api/stores/<slug:store_slug>/products/create/",
        api_views.api_create_product,
        name="api_create_product",
    ),
    path(
        "vendor/x/settings/", views.vendor_x_settings, name="vendor_x_settings"
    ),
    path(
        "vendor/x/credenntials/delete/",
        views.vendor_x_credentials_delete,
        name="vendor_x_credentials_delete",
    ),
]

if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL, document_root=settings.MEDIA_ROOT
    )
