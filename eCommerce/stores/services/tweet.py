# eCommerce/eCommerce/stores/services/tweeting.py
"""
Announcement helpers that respect per-vendor X/Twitter settings.

Public functions:
- announce_store(store)
- announce_product(product)

Behavior:
- Resolve the vendor's settings from the store > vendor > owner (User).
- Check that X posting is enabled and tokens exist.
- Optionally upload logo/product image.
- Post a tweet via the vendor's own tokens/consumer keys.
- Swallow network errors to avoid breaking core flows.
"""

from typing import Optional
import mimetypes

from .x_client import upload_media_for_vendor, post_text_tweet

ALLOWED_IMAGE_MIME = {"image/jpeg", "image/png", "image/gif"}


def _get_vendor_settings_from_store(store):
    """
    Resolve VendorSettings from a Store instance.

    Expected relations:
      Store.vendor -> Vendor
      Vendor.owner -> User
      User.vendor_settings -> VendorSettings (OneToOne)
    """
    vendor = getattr(store, "vendor", None)
    owner_user = getattr(vendor, "owner", None)
    return getattr(owner_user, "vendor_settings", None)


def _read_all_bytes_from_filefield(file_field) -> Optional[bytes]:
    """
    Safely read a Django File/ImageField to bytes. Returns None if not
    available. Ensures the file is closed after reading.
    """
    if not file_field:
        return None
    try:
        file_field.open("rb")
        return file_field.read()
    finally:
        try:
            file_field.close()
        except Exception:
            pass


def _guess_image_mime(filename: str, fallback: str = "image/jpeg") -> str:
    guessed = mimetypes.guess_type(filename or "")[0]
    if guessed in ALLOWED_IMAGE_MIME:
        return guessed
    return fallback


def _get_primary_image_filefield(product):
    """
    Return the FileField to use when tweeting a product image.
    - If you have a gallery like product.images (with ProductImage.image), prefer the primary.
    - Otherwise fall back to a single product.image field if your model has that.
    """
    rel = getattr(product, "images", None)
    if rel is not None and hasattr(rel, "filter"):
        img_obj = rel.filter(is_primary=True).first() or rel.first()
        if (
            img_obj
            and getattr(img_obj, "image", None)
            and getattr(img_obj.image, "name", "")
        ):
            return img_obj.image
    # Fallback: single ImageField directly on Product
    return getattr(product, "image", None)


def announce_store(store) -> None:
    """
    Tweet about a newly created store using the vendor's connected X
    account (if enabled).
    """
    vs = _get_vendor_settings_from_store(store)
    if not (vs and vs.x_enabled and vs.is_connected() and vs.post_new_store):
        return

    name = getattr(store, "name", "") or ""
    desc = (getattr(store, "description", "") or "").strip()
    lines = [f"New store open at StoreFront!\n{name}"]
    if desc:
        lines.append(desc)
    text = "\n".join(lines).strip()

    media_ids = None
    logo = getattr(store, "logo", None)
    if logo:
        try:
            b = _read_all_bytes_from_filefield(logo)
            if b:
                ctype = _guess_image_mime(getattr(logo, "name", "logo.jpg"))
                mid = upload_media_for_vendor(
                    vs,
                    b,
                    filename=getattr(logo, "name", "logo.jpg"),
                    content_type=ctype,
                )
                if mid:
                    media_ids = [mid]
        except Exception as e:
            print(f"X media upload failed: {e}")

    try:
        post_text_tweet(vs, text, media_ids=media_ids)
    except Exception as e:
        print(f"X post failed: {e}")


def announce_product(product) -> None:
    store = getattr(product, "store", None)
    if not store:
        return
    vs = _get_vendor_settings_from_store(store)
    if not (vs and vs.x_enabled and vs.is_connected() and vs.post_new_product):
        return

    store_name = getattr(store, "name", "our store")
    prod_name = getattr(product, "name", "") or ""
    price = getattr(product, "price", None)
    price_part = f", only ${price:.2f}!" if price is not None else "!"
    desc = (getattr(product, "description", "") or "").strip()
    text = "\n".join(
        filter(
            None,
            [f"New product at {store_name}: {prod_name}{price_part}", desc],
        )
    )[:280]

    media_ids = None
    file_field = _get_primary_image_filefield(product)
    if file_field and getattr(file_field, "name", ""):
        b = _read_all_bytes_from_filefield(file_field)
        print(
            f"[tweet] uploading {getattr(file_field, 'name', '')}, {len(b) if b else 0} bytes"
        )
        if b:
            ctype = _guess_image_mime(getattr(file_field, "name", "image.jpg"))
            try:
                mid = upload_media_for_vendor(
                    vs,
                    media_content_bytes=b,
                    filename=getattr(file_field, "name", "image.jpg"),
                    content_type=ctype,
                )
                print(f"[tweet] got media_id: {mid!r}")
                if mid:
                    media_ids = [mid]
            except Exception as e:
                print(f"[tweet] media upload failed: {e}")

    try:
        post_text_tweet(vs, text, media_ids=media_ids)
    except Exception as e:
        print(f"X post failed: {e}")
