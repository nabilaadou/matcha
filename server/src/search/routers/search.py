from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from src.auth.dependencies import get_current_session
from src.auth.schemas.session import Principal
from src.browse.schemas.browse import BrowsePage
from src.exceptions.http import NO_STORE_HEADERS
from src.search.services.search import SearchService
from src.search.schemas.search import SearchQuery

router = APIRouter(prefix="/users/search", tags=["search"])


@router.get("")
async def search(
    query: Annotated[SearchQuery, Query()],
    current: Annotated[Principal, Depends(get_current_session)],
    service: Annotated[SearchService, Depends()],
    response: Response,
) -> BrowsePage:
    response.headers.update(NO_STORE_HEADERS)
    return await service.search(current.user_id, query)
