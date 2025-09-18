"""Management command to (re)create the core auth groups.

Run once after migrations (safe to run multiple times). It creates the
"Buyers" and "Vendors" groups and assigns a focused permission set so
views can rely on group membership without custom permission classes.

Usage:
    python manage.py init_groups
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission
from django.apps import apps
from django.contrib.contenttypes.models import ContentType


def _collect_perms(model, *, codenames=None, prefix=None):
    """Return a list of Permission objects for a model.

    Either restrict by a list of explicit ``codenames`` or by a starting
    ``prefix`` (e.g. "view"). Both can be combined; each filter is applied.
    """
    ct = ContentType.objects.get_for_model(model)
    qs = Permission.objects.filter(content_type=ct)
    if prefix:
        qs = qs.filter(codename__startswith=prefix)
    if codenames:
        qs = qs.filter(codename__in=codenames)
    return list(qs)


class Command(BaseCommand):
    help = "Create or update Buyers and Vendors groups with permissions"

    def handle(self, *args, **kwargs):  # noqa: D401 (short, clear)
        # Ensure groups exist
        buyers, _ = Group.objects.get_or_create(name="Buyers")
        vendors, _ = Group.objects.get_or_create(name="Vendors")

        # Models we care about (lazy-loaded to avoid import cycles)
        Store = apps.get_model("stores", "Store")
        Product = apps.get_model("stores", "Product")
        Order = apps.get_model("stores", "Order")
        Review = apps.get_model("stores", "Review")

        # Buyer permissions: read access plus ability to create orders &
        # reviews. (Rely on app logic to scope objects to the user.)
        buyers.permissions.set(
            _collect_perms(Store, prefix="view")
            + _collect_perms(Product, prefix="view")
            + _collect_perms(Review, codenames=["add_review", "view_review"])
            + _collect_perms(Order, codenames=["add_order", "view_order"])
        )

        # Vendor permissions: full CRUD on store + product models, view
        # access to reviews and orders (creation handled elsewhere).
        vendors.permissions.set(
            _collect_perms(Store)
            + _collect_perms(Product)
            + _collect_perms(Review, prefix="view")
            + _collect_perms(Order, prefix="view")
        )

        self.stdout.write(self.style.SUCCESS("Groups initialized."))
