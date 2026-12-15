from hmac import compare_digest
from secrets import token_urlsafe
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse

from src.auth.cookies import AuthCookies
from src.auth.dependencies import get_current_session
from src.auth.schemas.password_reset import ForgotPasswordRequest, ResetPasswordRequest
from src.auth.schemas.registration import RegistrationRequest, VerifyEmailRequest
from src.auth.schemas.session import LoginRequest, Principal, SessionInfo
from src.auth.services.account import AccountService
from src.auth.services.google import GoogleService
from src.auth.services.login import LoginService
from src.auth.services.session import SessionService
from src.exceptions.http import (
    AUTH_HEADERS,
    NO_STORE_HEADERS,
    GoogleAuthorizationIncomplete,
    InvalidGoogleLoginState,
)

router = APIRouter(prefix="/auth", tags=["auth"])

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


@router.post("/register", status_code=202)
async def register_account(
    registration: RegistrationRequest,
    response: Response,
    account_service: Annotated[AccountService, Depends()],
) -> dict[str, str]:
    await account_service.register(registration)
    response.headers.update(NO_STORE_HEADERS)
    return {"message": "Check your email for a verification link"}


@router.post("/verify-email", status_code=204)
async def confirm_email(
    verification: VerifyEmailRequest,
    account_service: Annotated[AccountService, Depends()],
) -> Response:
    await account_service.verify_email(verification.token)
    return Response(status_code=204, headers=NO_STORE_HEADERS)


@router.post("/login")
async def login(
    credentials: LoginRequest,
    response: Response,
    login_service: Annotated[LoginService, Depends()],
) -> SessionInfo:
    session, tokens = await login_service.login_password(credentials)
    AuthCookies.set(response, tokens)
    return session


@router.post("/refresh")
async def refresh(
    request: Request,
    response: Response,
    session_service: Annotated[SessionService, Depends()],
) -> SessionInfo:
    session, tokens = await session_service.refresh(request.cookies.get("refresh_token"))
    AuthCookies.set(response, tokens)
    return session


@router.post("/logout", status_code=204)
async def logout(
    request: Request,
    session_service: Annotated[SessionService, Depends()],
) -> Response:
    await session_service.logout(
        request.cookies.get("refresh_token"),
        request.cookies.get("access_token"),
    )
    response = Response(status_code=204, headers=AUTH_HEADERS)
    AuthCookies.clear(response)
    return response


@router.get("/sessions")
async def list_sessions(
    response: Response,
    current: Annotated[Principal, Depends(get_current_session)],
    session_service: Annotated[SessionService, Depends()],
) -> list[SessionInfo]:
    response.headers.update(AUTH_HEADERS)
    return await session_service.list_active(current)


@router.delete("/sessions/{session_id}", status_code=204)
async def revoke_session(
    session_id: UUID,
    current: Annotated[Principal, Depends(get_current_session)],
    session_service: Annotated[SessionService, Depends()],
) -> Response:
    await session_service.revoke(current, session_id)
    response = Response(status_code=204, headers=AUTH_HEADERS)
    if session_id == current.session_id:
        AuthCookies.clear(response)
    return response


@router.post("/forgot-password", status_code=202)
async def forgot_password(
    account: ForgotPasswordRequest,
    response: Response,
    account_service: Annotated[AccountService, Depends()],
) -> dict[str, str]:
    await account_service.request_password_reset(account)
    response.headers.update(AUTH_HEADERS)
    return {"message": "If the account details match, a password reset link will be sent"}


@router.post("/reset-password", status_code=204)
async def reset_password(
    reset: ResetPasswordRequest,
    account_service: Annotated[AccountService, Depends()],
) -> Response:
    await account_service.reset_password(reset)
    response = Response(status_code=204, headers=AUTH_HEADERS)
    AuthCookies.clear(response)
    return response
