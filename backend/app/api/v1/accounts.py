"""Sign up, sign in, sign out and the user's own profile."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Request, Response, status

from app.accounts import service, sessions
from app.accounts.schemas import (
    DeleteAccountRequest,
    LoginRequest,
    ProfileResponse,
    RegisterRequest,
    SessionResponse,
    UpdateProfileRequest,
)
from app.accounts.sessions import REFRESH_TOKEN_LIFETIME, SessionTokens
from app.api.dependencies import ACCESS_COOKIE, REFRESH_COOKIE, SignedInUser, find_visitor
from app.core.config import get_auth_settings, get_demo_settings
from app.core.errors import AppError
from app.core.security import ACCESS_TOKEN_LIFETIME
from app.demo import service as demo

router = APIRouter(tags=["accounts"])

ACCESS_PATH = "/api/v1"
REFRESH_PATH = "/api/v1/auth"  # Only sent where it is needed.

RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE)]


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(
    request: RegisterRequest, http_request: Request, response: Response
) -> ProfileResponse:
    if get_demo_settings().demo_mode:
        profile, tokens = demo.register(request, find_visitor(http_request))
    else:
        profile, tokens = service.register(request)
    set_cookies(response, tokens)
    return profile


@router.post("/auth/login")
def log_in(request: LoginRequest, response: Response) -> ProfileResponse:
    profile, tokens = service.log_in(request.email, request.password.get_secret_value())
    set_cookies(response, tokens)
    return profile


@router.post("/auth/refresh")
def refresh(response: Response, refresh_token: RefreshCookie = None) -> SessionResponse:
    tokens = sessions.renew_session(refresh_token)
    if tokens is None:
        raise AppError(401, "NOT_SIGNED_IN", "Please sign in.")
    set_cookies(response, tokens)
    return SessionResponse(expires_in=int(ACCESS_TOKEN_LIFETIME.total_seconds()))


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def log_out(response: Response, refresh_token: RefreshCookie = None) -> None:
    sessions.end_session(refresh_token)
    _clear_cookies(response)


@router.get("/me")
def get_me(user: SignedInUser) -> ProfileResponse:
    return service.get_profile(user.id)


@router.patch("/me")
def update_me(user: SignedInUser, request: UpdateProfileRequest) -> ProfileResponse:
    return service.update_profile(user.id, request)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(user: SignedInUser, request: DeleteAccountRequest, response: Response) -> None:
    service.delete_account(user.id, request.password.get_secret_value())
    _clear_cookies(response)


def set_cookies(response: Response, tokens: SessionTokens) -> None:
    for name, value, path, lifetime in (
        (ACCESS_COOKIE, tokens.access_token, ACCESS_PATH, ACCESS_TOKEN_LIFETIME),
        (REFRESH_COOKIE, tokens.refresh_token, REFRESH_PATH, REFRESH_TOKEN_LIFETIME),
    ):
        response.set_cookie(
            name,
            value,
            path=path,
            max_age=int(lifetime.total_seconds()),
            httponly=True,  # JavaScript cannot read it.
            samesite="lax",
            secure=get_auth_settings().cookie_secure,
        )


def _clear_cookies(response: Response) -> None:
    secure = get_auth_settings().cookie_secure
    for name, path in ((ACCESS_COOKIE, ACCESS_PATH), (REFRESH_COOKIE, REFRESH_PATH)):
        response.delete_cookie(name, path=path, httponly=True, samesite="lax", secure=secure)
