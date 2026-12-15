from typing import Annotated

from fastapi import Cookie, Depends

from src.auth.schemas.session import Principal
from src.auth.services.session import SessionService


async def get_current_session(
    session_service: Annotated[SessionService, Depends()],
    access_token: Annotated[str | None, Cookie()] = None,
) -> Principal:
    return await session_service.current(access_token)
