from typing import Annotated

from fastapi import APIRouter, Depends, Response

from src.auth.repository.email_verification import EmailVerificationRepository
from src.auth.repository.user import UserRepository
from src.auth.schemas.registration import RegistrationRequest, VerifyEmailRequest
from src.auth.services.registration import register, verify_email
from src.core.settings import Settings, get_settings
from src.exceptions.http import NO_STORE_HEADERS

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=202)
async def register_account(
    registration: RegistrationRequest,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    users: Annotated[UserRepository, Depends()],
    verifications: Annotated[EmailVerificationRepository, Depends()],
) -> dict[str, str]:
    await register(users, verifications, str(settings.email_verification_url), registration)
    response.headers.update(NO_STORE_HEADERS)
    return {"message": "Check your email for a verification link"}


@router.post("/verify-email", status_code=204)
async def confirm_email(
    verification: VerifyEmailRequest,
    verifications: Annotated[EmailVerificationRepository, Depends()],
) -> Response:
    await verify_email(verifications, verification.token)
    return Response(status_code=204, headers=NO_STORE_HEADERS)
