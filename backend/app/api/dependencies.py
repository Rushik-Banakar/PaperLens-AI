"""Checks that run before an API function."""

from typing import Annotated

from fastapi import Cookie, Depends, Request

from app.accounts.sessions import CurrentUser, find_current_user
from app.core.config import get_auth_settings
from app.core.errors import AppError

ACCESS_COOKIE = "paperlens_access"
REFRESH_COOKIE = "paperlens_refresh"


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
