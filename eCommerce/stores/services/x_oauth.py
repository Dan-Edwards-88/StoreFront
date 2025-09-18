# eCommerce/eCommerce/stores/services/x_oauth.py
"""
UI-driven OAuth 1.0a PIN helpers for X/Twitter.

Workflow:
- start_pin_authorization_flow(request, vendor_settings) -> str authorization_url
  * Stores temporary request token/secret in the session.
- complete_pin_authorization_flow(request, vendor_settings, pin_code) -> (access_token, access_token_secret, handle)
    * Exchanges the PIN for user access tokens, cleans up session keys and returns them.

Requirements:
- VendorSettings must implement `get_consumer_keys()` -> (consumer_key, consumer_secret)
  returning either vendor-provided keys or platform keys from settings.
"""

from typing import Tuple
from requests_oauthlib import OAuth1Session

# Backward-compatible session keys (kept constant; one browser session == one user)
X_REQUEST_TOKEN_SESSION_KEY = "x_req_token"
X_REQUEST_TOKEN_SECRET_SESSION_KEY = "x_req_secret"

# Legacy aliases so existing imports don't break
REQ_TOKEN_KEY = X_REQUEST_TOKEN_SESSION_KEY
REQ_SECRET_KEY = X_REQUEST_TOKEN_SECRET_SESSION_KEY


def start_pin_flow(request, vendor_settings) -> str:
    """
    Begins the PIN-based OAuth 1.0a flow for the given vendor.
    Returns the URL the user should open in a new tab to authorize the app.
    """
    consumer_key, consumer_secret = vendor_settings.get_consumer_keys()
    if not consumer_key or not consumer_secret:
        raise RuntimeError(
            "No X/Twitter consumer key/secret configured. "
            "Add them in X settings or disable 'use own app'."
        )

    oauth_session = OAuth1Session(consumer_key, client_secret=consumer_secret)
    request_token_response = oauth_session.fetch_request_token(
        "https://api.twitter.com/oauth/request_token?oauth_callback=oob&x_auth_access_type=write"
    )

    request.session[X_REQUEST_TOKEN_SESSION_KEY] = request_token_response[
        "oauth_token"
    ]
    request.session[X_REQUEST_TOKEN_SECRET_SESSION_KEY] = (
        request_token_response["oauth_token_secret"]
    )

    authorization_url = oauth_session.authorization_url(
        "https://api.twitter.com/oauth/authorize"
    )
    return authorization_url


def complete_pin_flow(
    request, vendor_settings, pin_code: str
) -> Tuple[str, str, str]:
    """
    Completes the PIN-based OAuth flow and returns:
        (access_token, access_token_secret, screen_name_or_username)
    Cleans up temporary request tokens from the session.
    """
    consumer_key, consumer_secret = vendor_settings.get_consumer_keys()
    if not consumer_key or not consumer_secret:
        raise RuntimeError("No X/Twitter consumer key/secret configured.")

    request_token = request.session.get(X_REQUEST_TOKEN_SESSION_KEY)
    request_token_secret = request.session.get(
        X_REQUEST_TOKEN_SECRET_SESSION_KEY
    )
    if not (request_token and request_token_secret):
        raise RuntimeError(
            "PIN session expired. Start the X connection again."
        )

    oauth_session = OAuth1Session(
        client_key=consumer_key,
        client_secret=consumer_secret,
        resource_owner_key=request_token,
        resource_owner_secret=request_token_secret,
        verifier=pin_code.strip(),
    )
    access_token_response = oauth_session.fetch_access_token(
        "https://api.twitter.com/oauth/access_token"
    )

    # Always clean up the session keys after exchange
    request.session.pop(X_REQUEST_TOKEN_SESSION_KEY, None)
    request.session.pop(X_REQUEST_TOKEN_SECRET_SESSION_KEY, None)

    access_token = access_token_response["oauth_token"]
    access_token_secret = access_token_response["oauth_token_secret"]
    screen_name = (
        access_token_response.get("screen_name")
        or access_token_response.get("username")
        or ""
    )
    return access_token, access_token_secret, screen_name
