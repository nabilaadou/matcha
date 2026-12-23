from typing import Annotated

from fastapi import Cookie, Depends, Response

from src.auth.schemas.session import Principal
from src.auth.services.session import SessionService


async def get_current_session(
    response: Response,
    session_service: Annotated[SessionService, Depends()],
    access_token: Annotated[str | None, Cookie()] = None,
) -> Principal:
    principal = await session_service.current(access_token)
    response.headers["Cache-Control"] = "no-store"
    return principal
