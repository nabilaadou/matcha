from typing import Annotated

from fastapi import APIRouter, Depends, Response

from src.auth.dependencies import get_current_session
from src.auth.schemas.session import Principal
from src.exceptions.http import NO_STORE_HEADERS
from src.user.schemas.location import Location, LocationUpdate
from src.user.services.location import LocationService

router = APIRouter(prefix="/users/me/location", tags=["users"])


@router.get("")
async def get_location(
    current: Annotated[Principal, Depends(get_current_session)],
    location_service: Annotated[LocationService, Depends()],
    response: Response,
) -> Location | None:
    response.headers.update(NO_STORE_HEADERS)
    return await location_service.get(current.user_id)


@router.put("")
async def save_location(
    update: LocationUpdate,
    response: Response,
    current: Annotated[Principal, Depends(get_current_session)],
    location_service: Annotated[LocationService, Depends()],
) -> Location:
    response.headers.update(NO_STORE_HEADERS)
    return await location_service.save(current.user_id, update)


@router.delete("", status_code=204)
async def clear_location(
    current: Annotated[Principal, Depends(get_current_session)],
    location_service: Annotated[LocationService, Depends()],
) -> None:
    await location_service.clear(current.user_id)
