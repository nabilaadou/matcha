from hmac import compare_digest
from secrets import token_urlsafe
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse

from src.auth.cookies import AuthCookies
from src.auth.schemas.session import SessionInfo
from src.auth.services.google import GoogleService
from src.auth.services.login import LoginService
from src.exceptions.http import AUTH_HEADERS, GoogleAuthorizationIncomplete, InvalidGoogleLoginState

router = APIRouter()

LOGIN_TRANSACTION_KEY = "oauth_session"


@router.get("/google/login", response_class=RedirectResponse, status_code=302)
async def google_login(
    request: Request,
    google_service: Annotated[GoogleService, Depends()],
) -> RedirectResponse:
    secret = token_urlsafe(32)
    url = await google_service.create_login_url(secret)
    request.session[LOGIN_TRANSACTION_KEY] = secret
    return RedirectResponse(url, status_code=302, headers=AUTH_HEADERS)


@router.get("/google/callback")
async def google_callback(
    request: Request,
    response: Response,
    google_service: Annotated[GoogleService, Depends()],
    login_service: Annotated[LoginService, Depends()],
    state: str = "",
    code: str | None = None,
    error: str | None = None,
) -> SessionInfo:
    secret = request.session.get(LOGIN_TRANSACTION_KEY)
    if not isinstance(secret, str) or not compare_digest(
        state.encode(), google_service.transaction_value(secret, b"state").encode()
    ):
        raise InvalidGoogleLoginState

    request.session.pop(LOGIN_TRANSACTION_KEY)
    if error or not code:
        raise GoogleAuthorizationIncomplete

    identity = await google_service.authenticate(code, secret)
    session, tokens = await login_service.login_google(identity)
    AuthCookies.set(response, tokens)
    return session
