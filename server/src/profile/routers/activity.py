from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from src.auth.dependencies import get_current_session
from src.auth.schemas.session import Principal
from src.profile.schemas.activity import (
    AddKind,
    ActivityEntry,
    HistoryKind,
    RemoveKind,
)
from src.profile.services.activity import ActivityService

router = APIRouter(tags=["profiles"])


@router.get("/users/me/activity/{kind}")
async def profile_activity(
    kind: HistoryKind,
    current: Annotated[Principal, Depends(get_current_session)],
    activity_service: Annotated[ActivityService, Depends()],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ActivityEntry]:
    return await activity_service.history(current.user_id, kind, limit, offset)


@router.put("/profiles/{user_id}/{kind}", status_code=204)
async def add_activity(
    user_id: UUID,
    kind: AddKind,
    current: Annotated[Principal, Depends(get_current_session)],
    activity_service: Annotated[ActivityService, Depends()],
) -> None:
    await activity_service.add(current.user_id, user_id, kind)


@router.delete("/profiles/{user_id}/{kind}", status_code=204)
async def remove_activity(
    user_id: UUID,
    kind: RemoveKind,
    current: Annotated[Principal, Depends(get_current_session)],
    activity_service: Annotated[ActivityService, Depends()],
) -> None:
    await activity_service.remove(current.user_id, user_id, kind)
