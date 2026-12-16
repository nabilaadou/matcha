class BusinessError(Exception):
    pass


class WeakPassword(BusinessError):
    pass


class DuplicateRegistration(BusinessError):
    pass


class InvalidVerificationLink(BusinessError):
    pass


class InvalidGoogleResponse(BusinessError):
    pass


class DatabaseNotConfigured(BusinessError):
    pass


class DatabaseConnectionFailed(BusinessError):
    pass


class RegistrationFailed(BusinessError):
    pass


class VerificationDeliveryFailed(BusinessError):
    pass


class VerificationFailed(BusinessError):
    pass


class GoogleLoginUnavailable(BusinessError):
    pass


class GoogleAuthenticationFailed(BusinessError):
    pass


class InvalidCredentials(BusinessError):
    pass


class InvalidSession(BusinessError):
    pass


class AccountConflict(BusinessError):
    pass


class InvalidPasswordResetLink(BusinessError):
    pass


class PasswordResetFailed(BusinessError):
    pass


class PictureNotFound(BusinessError):
    pass


class PictureLimit(BusinessError):
    pass


class InvalidPicture(BusinessError):
    pass


class PictureTooLarge(BusinessError):
    pass


class StorageUnavailable(BusinessError):
    pass


class UnknownInterest(BusinessError):
    pass


class GeocodingUnavailable(BusinessError):
    pass


class GeocodingUnconfigured(BusinessError):
    pass


class NoCityFound(BusinessError):
    pass
