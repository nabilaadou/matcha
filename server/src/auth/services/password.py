from functools import lru_cache
from unicodedata import normalize

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from wordfreq import available_languages, top_n_list

from src.exceptions.business import WeakPassword


class PasswordService:
    _hasher = PasswordHasher()

    @staticmethod
    @lru_cache(maxsize=1)
    def _common_words() -> frozenset[str]:
        return frozenset(
            normalize("NFKC", word).casefold()
            for language in available_languages("small")
            for word in top_n_list(language, 10_000, wordlist="small")
        )

    def hash(self, password: str, username: str, email: str) -> str:
        normalized = normalize("NFKC", password).casefold().strip()
        candidate = normalized.rstrip("0123456789!@#$%^&*?._- ")
        if (
            not candidate
            or candidate in self._common_words()
            or candidate in {username, email, email.partition("@")[0]}
        ):
            raise WeakPassword
        return self._hasher.hash(password)

    def verify(self, password_hash: str, password: str) -> bool:
        try:
            return self._hasher.verify(password_hash, password)
        except VerifyMismatchError:
            return False
