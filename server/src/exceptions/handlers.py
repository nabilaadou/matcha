from fastapi import Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import Response

from src.exceptions.business import (
    BusinessError,
    UnknownInterest,
    StorageUnavailable,
    PictureTooLarge,
    InvalidPicture,
    PictureLimit,
    PictureNotFound,
    PasswordResetFailed,
    InvalidPasswordResetLink,
    AccountConflict,
    InvalidSession,
    InvalidCredentials,
    RegistrationFailed,
    VerificationDeliveryFailed,
    VerificationFailed,
    GoogleLoginUnavailable,
    GoogleAuthenticationFailed,
    DatabaseConnectionFailed,
    DatabaseNotConfigured,
    DuplicateRegistration,
    InvalidGoogleResponse,
    InvalidVerificationLink,
    WeakPassword,
)
from src.exceptions.http import (
    APIError,
    UnknownInterestHTTPError,
    StorageUnavailableHTTPError,
    PictureTooLargeHTTPError,
    InvalidPictureHTTPError,
    PictureLimitHTTPError,
    PictureNotFoundHTTPError,
    PasswordResetFailedHTTPError,
    InvalidPasswordResetLinkHTTPError,
    AccountConflictHTTPError,
    InvalidSessionHTTPError,
    InvalidCredentialsHTTPError,
    RegistrationUnavailable,
    VerificationEmailFailed,
    EmailVerificationUnavailable,
    GoogleSignInUnavailable,
    GoogleSignInFailed,
    DatabaseUnavailable,
    DuplicateRegistrationHTTPError,
    InvalidGoogleResponseHTTPError,
    InvalidVerificationLinkHTTPError,
    WeakPasswordHTTPError,
)

BUSINESS_HTTP_ERRORS: dict[type[BusinessError], type[APIError]] = {
    UnknownInterest: UnknownInterestHTTPError,
    StorageUnavailable: StorageUnavailableHTTPError,
    PictureTooLarge: PictureTooLargeHTTPError,
    InvalidPicture: InvalidPictureHTTPError,
    PictureLimit: PictureLimitHTTPError,
    PictureNotFound: PictureNotFoundHTTPError,
    PasswordResetFailed: PasswordResetFailedHTTPError,
    InvalidPasswordResetLink: InvalidPasswordResetLinkHTTPError,
    AccountConflict: AccountConflictHTTPError,
    InvalidSession: InvalidSessionHTTPError,
    InvalidCredentials: InvalidCredentialsHTTPError,
    RegistrationFailed: RegistrationUnavailable,
    VerificationDeliveryFailed: VerificationEmailFailed,
    VerificationFailed: EmailVerificationUnavailable,
    GoogleLoginUnavailable: GoogleSignInUnavailable,
    GoogleAuthenticationFailed: GoogleSignInFailed,
    DatabaseConnectionFailed: DatabaseUnavailable,
    DatabaseNotConfigured: DatabaseUnavailable,
    DuplicateRegistration: DuplicateRegistrationHTTPError,
    InvalidGoogleResponse: InvalidGoogleResponseHTTPError,
    InvalidVerificationLink: InvalidVerificationLinkHTTPError,
    WeakPassword: WeakPasswordHTTPError,
}


async def handle_business_error(request: Request, error: BusinessError) -> Response:
    http_error = BUSINESS_HTTP_ERRORS.get(type(error), APIError)
    return await http_exception_handler(request, http_error())
