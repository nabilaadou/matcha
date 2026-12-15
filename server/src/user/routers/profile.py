from typing import Annotated

from fastapi import APIRouter, Depends, Response

from src.auth.dependencies import get_current_session
from src.auth.schemas.session import Principal
from src.exceptions.http import NO_STORE_HEADERS
from src.user.models.profile import Profile
from src.user.schemas.profile import ProfileResponse, ProfileUpdate
from src.user.services.profile import ProfileService

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me/profile", response_model=ProfileResponse)
async def get_profile(
    response: Response,
    current: Annotated[Principal, Depends(get_current_session)],
    profile_service: Annotated[ProfileService, Depends()],
) -> Profile:
    response.headers.update(NO_STORE_HEADERS)
    return await profile_service.get(current.user_id)


@router.patch("/me/profile", response_model=ProfileResponse)
async def update_profile(
    update: ProfileUpdate,
    response: Response,
    current: Annotated[Principal, Depends(get_current_session)],
    profile_service: Annotated[ProfileService, Depends()],
) -> Profile:
    response.headers.update(NO_STORE_HEADERS)
    return await profile_service.update(current.user_id, update)
