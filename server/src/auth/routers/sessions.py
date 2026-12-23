from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response

from src.auth.cookies import AuthCookies
from src.auth.dependencies import get_current_session
from src.auth.schemas.session import Principal, SessionInfo
from src.auth.services.session import SessionService
from src.exceptions.http import AUTH_HEADERS

router = APIRouter()


@router.post("/refresh")
async def refresh(
    request: Request,
    response: Response,
    session_service: Annotated[SessionService, Depends()],
) -> SessionInfo:
    session, tokens = await session_service.refresh(request.cookies.get("refresh_token"))
    AuthCookies.set(response, tokens)
    return session


@router.post("/logout", status_code=204)
async def logout(
    request: Request,
    session_service: Annotated[SessionService, Depends()],
) -> Response:
    await session_service.logout(
        request.cookies.get("refresh_token"),
        request.cookies.get("access_token"),
    )
    response = Response(status_code=204, headers=AUTH_HEADERS)
    AuthCookies.clear(response)
    return response


@router.get("/sessions")
async def list_sessions(
    current: Annotated[Principal, Depends(get_current_session)],
    session_service: Annotated[SessionService, Depends()],
) -> list[SessionInfo]:
    return await session_service.list_active(current)


@router.delete("/sessions/{session_id}", status_code=204)
async def revoke_session(
    session_id: UUID,
    current: Annotated[Principal, Depends(get_current_session)],
    session_service: Annotated[SessionService, Depends()],
) -> Response:
    await session_service.revoke(current, session_id)
    response = Response(status_code=204, headers=AUTH_HEADERS)
    if session_id == current.session_id:
        AuthCookies.clear(response)
    return response
