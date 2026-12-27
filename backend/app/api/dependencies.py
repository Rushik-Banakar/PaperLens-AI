"""Checks that run before an API function."""

import secrets
from typing import Annotated

from fastapi import Cookie, Depends, Request

from app.accounts.sessions import CurrentUser, find_current_user
from app.core.config import get_auth_settings, get_demo_settings
from app.core.errors import AppError

ACCESS_COOKIE = "paperlens_access"
REFRESH_COOKIE = "paperlens_refresh"


def require_website(request: Request) -> None:
    """Online, only our website may call the API, except for the health check."""
    secret = get_demo_settings().proxy_secret
    if secret is None or request.url.path == "/api/v1/health":
        return
    sent = request.headers.get("x-proxy-secret", "")
    if not secrets.compare_digest(sent.encode(), secret.get_secret_value().encode()):
        raise AppError(403, "WEBSITE_ONLY", "Please use PaperLens AI through its website.")


def find_visitor(request: Request) -> str:
    """The network address of the visitor, to limit how often one of them can do something."""
    if get_demo_settings().proxy_secret is not None:  # Then our website has set this header.
        return request.headers.get("x-visitor-address", "unknown")[:100]
    return request.client.host if request.client else "unknown"


def not_in_demo() -> None:
    if get_demo_settings().demo_mode:
        raise AppError(
            403,
            "NOT_IN_DEMO",
            "The online demo cannot do this. It works in the version that you run yourself.",
        )


def require_trusted_origin(request: Request) -> None:
    """Stop other websites from changing data with the user's cookies (CSRF)."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    # Browsers add this header to every POST, PATCH and DELETE, and pages cannot fake it.
    if request.headers.get("origin") not in get_auth_settings().allowed_origins:
        raise AppError(403, "UNTRUSTED_ORIGIN", "This request did not come from PaperLens AI.")


def require_user(
    access_token: Annotated[str | None, Cookie(alias=ACCESS_COOKIE)] = None,
) -> CurrentUser:
    user = find_current_user(access_token)
    if user is None:
        raise AppError(401, "NOT_SIGNED_IN", "Please sign in.")
    return user


SignedInUser = Annotated[CurrentUser, Depends(require_user)]
