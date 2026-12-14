import asyncio
from functools import lru_cache
from hashlib import sha256
from secrets import token_urlsafe
from smtplib import SMTPException
from unicodedata import normalize
from urllib.parse import urlencode

from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError, VerifyMismatchError
from psycopg import Error as PsycopgError
from pydantic import ValidationError
from wordfreq import available_languages, top_n_list

from src.auth.repository.email_verification import EmailVerificationRepository
from src.auth.repository.user import UserRepository
from src.auth.schemas.registration import RegistrationRequest
from src.email.services.gmail import send_verification_email
from src.exceptions.business import (
    DuplicateRegistration,
    InvalidVerificationLink,
    RegistrationFailed,
    VerificationDeliveryFailed,
    VerificationFailed,
    WeakPassword,
)

password_hasher = PasswordHasher()


@lru_cache(maxsize=1)
def common_words() -> frozenset[str]:
    return frozenset(
        normalize("NFKC", word).casefold()
        for language in available_languages("small")
        for word in top_n_list(language, 10_000, wordlist="small")
    )


def hash_registration_password(password: str, username: str, email: str) -> str:
    normalized = normalize("NFKC", password).casefold().strip()
    candidate = normalized.rstrip("0123456789!@#$%^&*?._- ")
    if (
        not candidate
        or candidate in common_words()
        or candidate in {username, email, email.partition("@")[0]}
    ):
        raise WeakPassword
    return password_hasher.hash(password)


def verify_registration_password(password_hash: str, password: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


async def register(
    users: UserRepository,
    verifications: EmailVerificationRepository,
    verification_url: str,
    registration: RegistrationRequest,
) -> None:
    email = registration.email.lower()
    password = registration.password.get_secret_value()
    try:
        password_hash = await asyncio.to_thread(
            hash_registration_password, password, registration.username, email
        )
        token = token_urlsafe(32)
        token_hash = sha256(token.encode()).digest()
        link = f"{verification_url}?{urlencode({'token': token})}"

        user_id = await users.create(
            email=email,
            username=registration.username,
            first_name=registration.first_name,
            last_name=registration.last_name,
            password_hash=password_hash,
        )
        if user_id is None:
            existing = await users.find_unverified_for_update(email, registration.username)
            if existing is None or not await asyncio.to_thread(
                verify_registration_password, existing[1], password
            ):
                raise DuplicateRegistration
            user_id = existing[0]

        await verifications.save(user_id, email, token_hash)
    except (Argon2Error, InvalidHashError, PsycopgError):
        raise RegistrationFailed from None

    try:
        await send_verification_email(email, link)
    except ValidationError:
        raise RegistrationFailed from None
    except (SMTPException, OSError, ValueError):
        raise VerificationDeliveryFailed from None


async def verify_email(verifications: EmailVerificationRepository, token: str) -> None:
    token_hash = sha256(token.encode()).digest()
    try:
        verified = await verifications.consume(token_hash)
    except PsycopgError:
        raise VerificationFailed from None
    if not verified:
        raise InvalidVerificationLink
