"""Template context helpers.

Currently only exposes a global cart item count.
"""

from . import cart as scart


def cart_count(request):
    """Return a dict with total item count across all carts.

    Defensive try/except avoids a session edge case breaking pages.
    """
    try:
        total = scart.total_count(request)
    except Exception:  # pragma: no cover (rare session edge case)
        total = 0
    return {"cart_count": total}
