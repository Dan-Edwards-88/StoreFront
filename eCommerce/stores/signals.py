"""Signal handlers for the app.

When an order ships or completes mark matching unverified reviews.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Order, Review


@receiver(post_save, sender=Order)
def mark_reviews_verified(sender, instance: Order, **kwargs):
    """Mark unverified reviews once an order is shipped or done."""
    if instance.status in [Order.Status.SHIPPED, Order.Status.COMPLETED]:
        items_rel = getattr(
            instance, "items", None
        )  # related manager (OrderItem)
        if items_rel is None:  # safety fallback
            return
        product_ids = items_rel.values_list("product_id", flat=True)
        Review.objects.filter(
            user=instance.user,
            product_id__in=product_ids,
            verified=False,
        ).update(verified=True)
