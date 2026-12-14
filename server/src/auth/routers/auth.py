from hmac import compare_digest
from secrets import token_urlsafe
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse

from src.auth.services.google import (
    GOOGLE_ISSUER,
    authenticate_google,
    create_google_login_url,
    transaction_value,
)
from src.core.settings import Settings, get_settings
from src.exceptions.http import (
    AUTH_HEADERS,
    GoogleAuthorizationIncomplete,
    InvalidGoogleLoginState,
)

router = APIRouter(prefix="/auth", tags=["auth"])

LOGIN_TRANSACTION_KEY = "oauth_session"


@router.get("/login", response_class=RedirectResponse, status_code=302)
async def login(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> RedirectResponse:
    secret = token_urlsafe(32)
    url = await create_google_login_url(settings, secret)
    request.session[LOGIN_TRANSACTION_KEY] = secret
    return RedirectResponse(url, status_code=302, headers=AUTH_HEADERS)


@router.get("/callback", response_class=JSONResponse)
async def callback(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    state: str = "",
    code: str | None = None,
    error: str | None = None,
) -> JSONResponse:
    secret = request.session.get(LOGIN_TRANSACTION_KEY)
    if not isinstance(secret, str) or not compare_digest(
        state.encode(), transaction_value(secret, b"state").encode()
    ):
        raise InvalidGoogleLoginState

    request.session.pop(LOGIN_TRANSACTION_KEY)
    if error or not code:
        raise GoogleAuthorizationIncomplete

    subject = await authenticate_google(settings, code, secret)
    return JSONResponse({"issuer": GOOGLE_ISSUER, "subject": subject}, headers=AUTH_HEADERS)
