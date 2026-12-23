from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Form, Response, UploadFile

from src.auth.dependencies import get_current_session
from src.auth.schemas.session import Principal
from src.exceptions.http import NO_STORE_HEADERS
from src.profile.schemas.picture import Picture
from src.profile.services.picture import PictureService

router = APIRouter(tags=["profiles"])


@router.post("/users/me/pictures", status_code=201)
async def upload_picture(
    file: UploadFile,
    current: Annotated[Principal, Depends(get_current_session)],
    picture_service: Annotated[PictureService, Depends()],
    is_profile_picture: Annotated[bool, Form()] = False,
) -> Picture:
    return await picture_service.upload(current.user_id, file, is_profile_picture)


@router.get("/users/me/pictures")
async def list_pictures(
    current: Annotated[Principal, Depends(get_current_session)],
    picture_service: Annotated[PictureService, Depends()],
) -> list[Picture]:
    return await picture_service.list_pictures(current.user_id)


@router.get("/users/me/pictures/{picture_id}", response_class=Response)
async def read_picture(
    picture_id: UUID,
    current: Annotated[Principal, Depends(get_current_session)],
    picture_service: Annotated[PictureService, Depends()],
) -> Response:
    data = await picture_service.read(current.user_id, picture_id)
    return Response(data, media_type="image/webp", headers=NO_STORE_HEADERS)


@router.put("/users/me/pictures/{picture_id}/primary", status_code=204)
async def select_primary(
    picture_id: UUID,
    current: Annotated[Principal, Depends(get_current_session)],
    picture_service: Annotated[PictureService, Depends()],
) -> None:
    await picture_service.select_primary(current.user_id, picture_id)


@router.delete("/users/me/pictures/{picture_id}", status_code=204)
async def delete_picture(
    picture_id: UUID,
    current: Annotated[Principal, Depends(get_current_session)],
    picture_service: Annotated[PictureService, Depends()],
) -> None:
    await picture_service.delete(current.user_id, picture_id)


@router.get("/users/{user_id}/picture", response_class=Response)
async def read_user_picture(
    user_id: UUID,
    current: Annotated[Principal, Depends(get_current_session)],
    picture_service: Annotated[PictureService, Depends()],
) -> Response:
    data = await picture_service.read_primary(current.user_id, user_id)
    return Response(data, media_type="image/webp", headers=NO_STORE_HEADERS)


@router.get("/profiles/{user_id}/pictures/{picture_id}", response_class=Response)
async def view_picture(
    user_id: UUID,
    picture_id: UUID,
    current: Annotated[Principal, Depends(get_current_session)],
    picture_service: Annotated[PictureService, Depends()],
) -> Response:
    data = await picture_service.read_public(current.user_id, user_id, picture_id)
    return Response(data, media_type="image/webp", headers=NO_STORE_HEADERS)
