from typing import Annotated

from fastapi import Depends, HTTPException

from src.auth.dependencies import get_current_session
from src.auth.schemas.session import Principal
from src.profile.services.profile import ProfileService


async def require_complete_profile(
    current: Annotated[Principal, Depends(get_current_session)],
    profiles: Annotated[ProfileService, Depends()],
) -> Principal:
    profile = await profiles.get(current.user_id)
    if profile.missing_fields:
        raise HTTPException(
            status_code=409,
            detail=f"Complete your profile before browsing. Missing {', '.join(profile.missing_fields)}.",
        )
    return current
