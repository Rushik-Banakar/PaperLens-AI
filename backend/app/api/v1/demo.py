"""Start the online demo without an account."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Request, Response, status

from app.accounts import service as accounts
from app.accounts.schemas import ProfileResponse
from app.accounts.sessions import find_current_user
from app.api.dependencies import ACCESS_COOKIE, find_visitor
from app.api.v1.accounts import set_cookies
from app.demo import service

router = APIRouter(prefix="/demo", tags=["demo"])


@router.post("", status_code=status.HTTP_201_CREATED)
def start_demo(
    request: Request,
    response: Response,
    access_token: Annotated[str | None, Cookie(alias=ACCESS_COOKIE)] = None,
) -> ProfileResponse:
    user = find_current_user(access_token)
    if user is not None:  # Clicked again: go on with the same demo.
        response.status_code = status.HTTP_200_OK
        return accounts.get_profile(user.id)
    profile, tokens = service.start(find_visitor(request))
    set_cookies(response, tokens)
    return profile
