from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from src.auth.dependencies import get_current_session
from src.auth.schemas.session import Principal
from src.profile.schemas.profile import Profile, ProfileResponse, ProfileUpdate, PublicProfile
from src.profile.services.profile import ProfileService
from src.profile.services.public_profile import PublicProfileService

router = APIRouter(tags=["profiles"])


@router.get("/users/me/profile", response_model=ProfileResponse)
async def get_profile(
    current: Annotated[Principal, Depends(get_current_session)],
    profile_service: Annotated[ProfileService, Depends()],
) -> Profile:
    return await profile_service.get(current.user_id)


@router.patch("/users/me/profile", response_model=ProfileResponse)
async def update_profile(
    update: ProfileUpdate,
    current: Annotated[Principal, Depends(get_current_session)],
    profile_service: Annotated[ProfileService, Depends()],
) -> Profile:
    return await profile_service.update(current.user_id, update)


@router.get("/profiles/{user_id}")
async def view_profile(
    user_id: UUID,
    current: Annotated[Principal, Depends(get_current_session)],
    profile_service: Annotated[PublicProfileService, Depends()],
) -> PublicProfile:
    return await profile_service.view(current.user_id, user_id)
