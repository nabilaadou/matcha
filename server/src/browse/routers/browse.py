from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from src.auth.dependencies import get_current_session
from src.auth.schemas.session import Principal
from src.browse.schemas.browse import BrowseRequest, BrowseResult
from src.browse.services.browse import BrowseService
from src.exceptions.http import NO_STORE_HEADERS

router = APIRouter(prefix="/users/browse", tags=["browse"])


@router.get("")
async def browse(
    query: Annotated[BrowseRequest, Query()],
    current: Annotated[Principal, Depends(get_current_session)],
    browse_service: Annotated[BrowseService, Depends()],
    response: Response,
) -> BrowseResult:
    response.headers.update(NO_STORE_HEADERS)
    return await browse_service.list_profiles(current.user_id, query)
