from time import time

from fastapi import Response

from src.auth.schemas.session import Tokens
from src.auth.services.jwt import JWTService


class AuthCookies:
    @staticmethod
    def set(response: Response, tokens: Tokens) -> None:
        response.headers["Cache-Control"] = "no-store"
        remaining = max(0, tokens.expires - int(time()))
        response.set_cookie(
            "access_token",
            tokens.access,
            max_age=min(JWTService.ACCESS_SECONDS, remaining),
            httponly=True,
            secure=True,
            samesite="lax",
        )
        response.set_cookie(
            "refresh_token",
            tokens.refresh,
            max_age=remaining,
            path="/auth",
            httponly=True,
            secure=True,
            samesite="lax",
        )


    @staticmethod
    def clear(response: Response) -> None:
        response.delete_cookie("access_token", secure=True, httponly=True)
        response.delete_cookie("refresh_token", path="/auth", secure=True, httponly=True)
