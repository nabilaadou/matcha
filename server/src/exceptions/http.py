from fastapi import HTTPException

NO_STORE_HEADERS = {"Cache-Control": "no-store"}
AUTH_HEADERS = {**NO_STORE_HEADERS, "Referrer-Policy": "no-referrer"}


class APIError(HTTPException):
    status_code = 500
    detail = "Internal server error"
    headers = NO_STORE_HEADERS

    def __init__(self) -> None:
        super().__init__(self.status_code, self.detail, self.headers)


class WeakPasswordHTTPError(APIError):
    status_code = 422
    detail = "Choose a password that does not use a common word"


class DuplicateRegistrationHTTPError(APIError):
    status_code = 409
    detail = "Email or username is already in use"


class RegistrationUnavailable(APIError):
    status_code = 503
    detail = "Registration is unavailable"


class VerificationEmailFailed(APIError):
    status_code = 502
    detail = "Unable to send the verification email"


class EmailVerificationUnavailable(APIError):
    status_code = 503
    detail = "Email verification is unavailable"


class InvalidVerificationLinkHTTPError(APIError):
    status_code = 400
    detail = "Invalid or expired verification link"


class DatabaseUnavailable(APIError):
    status_code = 503
    detail = "Database is unavailable"


class GoogleHTTPError(APIError):
    headers = AUTH_HEADERS


class GoogleSignInUnavailable(GoogleHTTPError):
    status_code = 502
    detail = "Google sign-in is unavailable"


class InvalidGoogleLoginState(GoogleHTTPError):
    status_code = 400
    detail = "Invalid login state"


class GoogleAuthorizationIncomplete(GoogleHTTPError):
    status_code = 400
    detail = "Authorization was not completed"


class GoogleSignInFailed(GoogleHTTPError):
    status_code = 401
    detail = "Google sign-in failed"


class InvalidGoogleResponseHTTPError(GoogleHTTPError):
    status_code = 502
    detail = "Invalid Google sign-in response"


class InvalidCredentialsHTTPError(APIError):
    status_code = 401
    detail = "Invalid username or password"


class InvalidSessionHTTPError(APIError):
    status_code = 401
    detail = "Invalid or expired session"


class AccountConflictHTTPError(APIError):
    status_code = 409
    detail = "This email already belongs to another account"


class InvalidPasswordResetLinkHTTPError(APIError):
    status_code = 400
    detail = "Invalid or expired password reset link"


class PasswordResetFailedHTTPError(APIError):
    status_code = 503
    detail = "Password reset is unavailable"


class PictureNotFoundHTTPError(APIError):
    status_code = 404
    detail = "Picture not found"


class PictureLimitHTTPError(APIError):
    status_code = 409
    detail = "You can upload up to five pictures"


class InvalidPictureHTTPError(APIError):
    status_code = 422
    detail = "Provide a valid JPEG, PNG or WebP image of at most 20 megapixels"


class PictureTooLargeHTTPError(APIError):
    status_code = 413
    detail = "Pictures must be 5 MiB or smaller"


class StorageUnavailableHTTPError(APIError):
    status_code = 503
    detail = "Picture storage unavailable"


class UnknownInterestHTTPError(APIError):
    status_code = 422
    detail = "Choose interests from the available catalog"


class GeocodingUnavailableHTTPError(APIError):
    status_code = 503
    detail = "City lookup is unavailable. Try again or move the pin."


class GeocodingUnconfiguredHTTPError(APIError):
    status_code = 503
    detail = "Device location needs a LocationIQ token. Try again or move the pin."


class NoCityFoundHTTPError(APIError):
    status_code = 422
    detail = "No city was found at this position. Try again or move the pin."
