from typing import Annotated

from fastapi import APIRouter, Depends, Response

from src.auth.cookies import AuthCookies
from src.auth.schemas.password_reset import ForgotPasswordRequest, ResetPasswordRequest
from src.auth.schemas.registration import RegistrationRequest, VerifyEmailRequest
from src.auth.schemas.session import LoginRequest, SessionInfo
from src.auth.services.account import AccountService
from src.auth.services.login import LoginService
from src.exceptions.http import AUTH_HEADERS, NO_STORE_HEADERS

router = APIRouter()


@router.post("/register", status_code=202)
async def register_account(
    registration: RegistrationRequest,
    account_service: Annotated[AccountService, Depends()],
) -> dict[str, str]:
    await account_service.register(registration)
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


@router.post("/forgot-password", status_code=202)
async def forgot_password(
    account: ForgotPasswordRequest,
    account_service: Annotated[AccountService, Depends()],
) -> dict[str, str]:
    await account_service.request_password_reset(account)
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
