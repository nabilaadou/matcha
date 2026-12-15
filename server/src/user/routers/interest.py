from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from src.auth.dependencies import get_current_session
from src.auth.schemas.session import Principal
from src.exceptions.http import NO_STORE_HEADERS
from src.user.schemas.interest import Tag
from src.user.services.interest import InterestService

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/interests", dependencies=[Depends(get_current_session)])
async def search_interests(
    interest_service: Annotated[InterestService, Depends()],
    q: Annotated[str, Query(max_length=41)] = "",
) -> list[str]:
    return await interest_service.search(q.strip().removeprefix("#").casefold())


@router.get("/me/interests")
async def list_interests(
    current: Annotated[Principal, Depends(get_current_session)],
    interest_service: Annotated[InterestService, Depends()],
    response: Response,
) -> list[str]:
    response.headers.update(NO_STORE_HEADERS)
    return await interest_service.list_interests(current.user_id)


@router.put("/me/interests", status_code=204)
async def add_interests(
    tags: list[Tag],
    current: Annotated[Principal, Depends(get_current_session)],
    interest_service: Annotated[InterestService, Depends()],
) -> None:
    await interest_service.add(current.user_id, tags)


@router.delete("/me/interests", status_code=204)
async def remove_interests(
    tags: list[Tag],
    current: Annotated[Principal, Depends(get_current_session)],
    interest_service: Annotated[InterestService, Depends()],
) -> None:
    await interest_service.remove(current.user_id, tags)
