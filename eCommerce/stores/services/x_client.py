# eCommerce/eCommerce/stores/services/x_client.py
"""Vendor scoped X (Twitter) client helpers.

Build an OAuth1 session for a vendor (via ``VendorSettings``) then post
text tweets or upload media for that vendor.
"""

from __future__ import annotations
from typing import Iterable, Optional, Any
from requests_oauthlib import OAuth1Session
from requests import Response
import math
import time


UPLOAD_URL = "https://upload.twitter.com/1.1/media/upload.json"
TWEET_URL = "https://api.x.com/2/tweets"


def _resolve_oauth_session_for_vendor(
    vendor_settings,
) -> Optional[OAuth1Session]:
    """Return session if vendor has consumer keys and user tokens."""
    if not vendor_settings or not vendor_settings.is_connected():
        return None

    consumer_key, consumer_secret = vendor_settings.get_consumer_keys()
    if not consumer_key or not consumer_secret:
        return None

    return OAuth1Session(
        client_key=consumer_key,
        client_secret=consumer_secret,
        resource_owner_key=vendor_settings.x_access_token,
        resource_owner_secret=vendor_settings.x_access_token_secret,
    )


def post_text_tweet(
    vendor_settings,
    text: str,
    media_ids: Optional[Iterable[str]] = None,
    timeout_seconds: int = 15,
) -> Optional[dict]:
    """Post text tweet (with optional media) for vendor.

    Return JSON on success or None if vendor not connected. Raise for
    HTTP errors.
    """
    oauth_session = _resolve_oauth_session_for_vendor(vendor_settings)
    if not oauth_session:
        return None

    payload: dict[str, Any] = {"text": (text or "")[:280]}
    if media_ids:
        payload["media"] = {"media_ids": [str(m) for m in media_ids]}

    resp: Response = oauth_session.post(
        TWEET_URL, json=payload, timeout=timeout_seconds
    )
    resp.raise_for_status()
    return resp.json()


def upload_media_for_vendor(
    vendor_settings,
    media_content_bytes: bytes,
    filename: str = "image.jpg",
    content_type: str = "image/jpeg",
    timeout_seconds: int = 60,
) -> Optional[str]:
    """Chunked upload then return media id on success."""
    oauth = _resolve_oauth_session_for_vendor(vendor_settings)
    if not oauth:
        return None

    total = len(media_content_bytes)

    # INIT
    init: Response = oauth.post(
        UPLOAD_URL,
        data={
            "command": "INIT",
            "total_bytes": str(total),
            "media_type": content_type,
        },
        timeout=timeout_seconds,
    )
    init.raise_for_status()
    j = init.json() or {}
    media_id = str(j.get("media_id") or j.get("media_id_string") or "")
    if not media_id:
        raise RuntimeError(f"v2 INIT returned no media_id: {init.text}")

    # APPEND (5MB chunks)
    CHUNK = 5 * 1024 * 1024
    for seg in range(math.ceil(total / CHUNK)):
        start, end = seg * CHUNK, (seg + 1) * CHUNK
        chunk = media_content_bytes[start:end]
        app: Response = oauth.post(
            UPLOAD_URL,
            data={
                "command": "APPEND",
                "media_id": media_id,
                "segment_index": str(seg),
            },
            files={"media": (filename, chunk, content_type)},
            timeout=max(30, timeout_seconds),
        )
        app.raise_for_status()

    # FINALIZE
    fin: Response = oauth.post(
        UPLOAD_URL,
        data={"command": "FINALIZE", "media_id": media_id},
        timeout=timeout_seconds,
    )
    fin.raise_for_status()
    info = fin.json() or {}
    proc = info.get("processing_info") or {}
    state = proc.get("state")

    # Poll for non-image media
    if state and state not in {"succeeded", "failed"}:
        deadline = time.time() + 40
        delay = int(proc.get("check_after_secs", 2))
        while time.time() < deadline:
            time.sleep(delay)
            st: Response = oauth.get(
                UPLOAD_URL,
                params={"command": "STATUS", "media_id": media_id},
                timeout=timeout_seconds,
            )
            st.raise_for_status()
            pi = (st.json() or {}).get("processing_info") or {}
            state = pi.get("state")
            if state in {"succeeded", "failed"}:
                break
            delay = int(pi.get("check_after_secs", delay))
        if state != "succeeded":
            raise RuntimeError(f"media processing did not succeed: {pi}")

    return media_id
