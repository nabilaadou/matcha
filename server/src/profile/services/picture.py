import asyncio
import logging
from io import BytesIO
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import Depends, UploadFile
from PIL import Image, ImageOps

from src.exceptions.business import (
    InvalidPicture,
    InvalidSession,
    PictureLimit,
    PictureNotFound,
    PictureTooLarge,
    StorageUnavailable,
)
from src.exceptions.http import ProfileNotFound
from src.profile.repository.picture import PictureRepository
from src.profile.repository.profile import ProfileRepository
from src.profile.schemas.picture import Picture
from src.profile.services.blob import BlobService


logger = logging.getLogger(__name__)


class PictureService:
    MAX_BYTES = 5 * 1024 * 1024

    def __init__(
        self,
        picture_repository: Annotated[PictureRepository, Depends()],
        profile_repository: Annotated[ProfileRepository, Depends()],
        blob_service: Annotated[BlobService, Depends()],
    ) -> None:
        self.picture_repository = picture_repository
        self.profile_repository = profile_repository
        self.blob_service = blob_service

    @staticmethod
    def _prepare(data: bytes) -> bytes:
        try:
            with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as source:
                if source.width * source.height > 20_000_000 or getattr(source, "is_animated", False):
                    raise InvalidPicture
                image = ImageOps.exif_transpose(source)
                image.thumbnail((2048, 2048))
                image.info.clear()
                output = BytesIO()
                image.save(output, "WEBP", quality=85)
                return output.getvalue()
        except (Image.DecompressionBombError, OSError, ValueError, SyntaxError):
            raise InvalidPicture from None

    async def _lock(self, user_id: UUID) -> None:
        if not await self.profile_repository.lock(user_id):
            raise InvalidSession

    async def list_pictures(self, user_id: UUID) -> list[Picture]:
        return await self.picture_repository.list_pictures(user_id)

    async def upload(self, user_id: UUID, file: UploadFile, primary: bool) -> Picture:
        data = await file.read(self.MAX_BYTES + 1)
        if len(data) > self.MAX_BYTES:
            raise PictureTooLarge
        image = await asyncio.to_thread(self._prepare, data)
        await self._lock(user_id)
        pictures = await self.list_pictures(user_id)
        if len(pictures) >= 5:
            raise PictureLimit
        picture = Picture(id=uuid4(), is_profile_picture=not pictures)
        await self.picture_repository.create(user_id, picture)
        if primary and pictures:
            await self.picture_repository.select_primary(user_id, picture.id)
            picture.is_profile_picture = True
        await self.blob_service.upload(picture.id, image)
        return picture

    async def read(self, user_id: UUID, picture_id: UUID) -> bytes:
        pictures = await self.list_pictures(user_id)
        if not any(p.id == picture_id for p in pictures):
            raise PictureNotFound
        return await self.blob_service.read(picture_id)

    async def read_primary(self, viewer_id: UUID, user_id: UUID) -> bytes:
        picture_id = await self.picture_repository.get_visible_primary(viewer_id, user_id)
        if picture_id is None:
            raise PictureNotFound
        return await self.blob_service.read(picture_id)

    async def select_primary(self, user_id: UUID, picture_id: UUID) -> None:
        await self._lock(user_id)
        pictures = await self.list_pictures(user_id)
        if not any(p.id == picture_id for p in pictures):
            raise PictureNotFound
        await self.picture_repository.select_primary(user_id, picture_id)

    async def delete(self, user_id: UUID, picture_id: UUID) -> None:
        await self._lock(user_id)
        pictures = await self.list_pictures(user_id)
        target = next((p for p in pictures if p.id == picture_id), None)
        if target is None:
            raise PictureNotFound
        await self.picture_repository.delete(user_id, picture_id)
        pictures.remove(target)
        if target.is_profile_picture and pictures:
            await self.picture_repository.select_primary(user_id, pictures[0].id)
        # Commit the shared request transaction before deleting the blob.
        await self.picture_repository.connection.commit()
        try:
            await self.blob_service.delete(picture_id)
        except StorageUnavailable:
            logger.warning("Could not delete blob for removed profile picture %s", picture_id)

    async def read_public(self, viewer_id: UUID, user_id: UUID, picture_id: UUID) -> bytes:
        profile = await self.profile_repository.get_public(viewer_id, user_id)
        if profile is None:
            raise ProfileNotFound
        if picture_id not in profile.picture_ids:
            raise PictureNotFound
        return await self.blob_service.read(picture_id)
