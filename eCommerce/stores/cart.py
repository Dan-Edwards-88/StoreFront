"""Session backed cart helpers supporting many stores per user.

Structure::
    session['carts'] = { '<store_id>': { '<product_id>': qty } }

Mutations set ``session.modified`` so Django persists the change.
"""

from typing import Dict

CARTS_KEY = "carts"


def _ensure_carts(request) -> Dict[str, Dict[str, int]]:
    """Return the carts mapping creating it when absent."""
    carts = request.session.get(CARTS_KEY)
    if not isinstance(carts, dict):
        carts = {}
        request.session[CARTS_KEY] = carts
    return carts


def get_cart(request, store_id: int) -> Dict[str, int]:
    """Return the per store cart creating it when missing."""
    carts = _ensure_carts(request)
    return carts.setdefault(str(store_id), {})


def add_item(request, store_id: int, product_id: int, qty: int = 1):
    """Increment a product quantity (floor to one)."""
    cart = get_cart(request, store_id)
    pid = str(product_id)
    cart[pid] = cart.get(pid, 0) + max(1, int(qty))
    request.session.modified = True


def set_item(request, store_id: int, product_id: int, qty: int):
    """Set quantity explicitly remove when qty <= zero."""
    cart = get_cart(request, store_id)
    pid = str(product_id)
    if qty <= 0:
        cart.pop(pid, None)
    else:
        cart[pid] = int(qty)
    request.session.modified = True


def remove_item(request, store_id: int, product_id: int):
    """Remove a product from a cart if present."""
    cart = get_cart(request, store_id)
    cart.pop(str(product_id), None)
    request.session.modified = True


def clear_store(request, store_id: int):
    """Delete the cart for one store."""
    carts = _ensure_carts(request)
    carts.pop(str(store_id), None)
    request.session.modified = True


def total_count(request) -> int:
    """Return sum of item counts across all carts."""
    carts = _ensure_carts(request)
    return sum(sum(store_cart.values()) for store_cart in carts.values())


def count_for_store(request, store_id: int) -> int:
    """Return total quantity for a store cart."""
    return sum(get_cart(request, store_id).values())
