from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Form, Response, UploadFile

from src.auth.dependencies import get_current_session
from src.auth.schemas.session import Principal
from src.exceptions.http import NO_STORE_HEADERS
from src.user.schemas.picture import Picture
from src.user.services.picture import PictureService

router = APIRouter(prefix="/users/me/pictures", tags=["users"])


@router.post("", status_code=201)
async def upload_picture(
    file: UploadFile,
    current: Annotated[Principal, Depends(get_current_session)],
    picture_service: Annotated[PictureService, Depends()],
    is_profile_picture: Annotated[bool, Form()] = False,
) -> Picture:
    return await picture_service.upload(current.user_id, file, is_profile_picture)


@router.get("")
async def list_pictures(
    current: Annotated[Principal, Depends(get_current_session)],
    picture_service: Annotated[PictureService, Depends()],
    response: Response,
) -> list[Picture]:
    response.headers.update(NO_STORE_HEADERS)
    return await picture_service.list_pictures(current.user_id)


@router.get("/{picture_id}", response_class=Response)
async def read_picture(
    picture_id: UUID,
    current: Annotated[Principal, Depends(get_current_session)],
    picture_service: Annotated[PictureService, Depends()],
) -> Response:
    data = await picture_service.read(current.user_id, picture_id)
    return Response(data, media_type="image/webp", headers=NO_STORE_HEADERS)


@router.put("/{picture_id}/primary", status_code=204)
async def select_primary(
    picture_id: UUID,
    current: Annotated[Principal, Depends(get_current_session)],
    picture_service: Annotated[PictureService, Depends()],
) -> None:
    await picture_service.select_primary(current.user_id, picture_id)


@router.delete("/{picture_id}", status_code=204)
async def delete_picture(
    picture_id: UUID,
    current: Annotated[Principal, Depends(get_current_session)],
    picture_service: Annotated[PictureService, Depends()],
) -> None:
    await picture_service.delete(current.user_id, picture_id)
