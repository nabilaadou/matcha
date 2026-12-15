import asyncio
from io import BytesIO
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import Depends, UploadFile
from PIL import Image, ImageOps

from src.exceptions.business import (
    InvalidPicture, InvalidSession, PictureLimit, PictureNotFound, PictureTooLarge,
)
from src.user.repository.picture import PictureRepository
from src.user.repository.profile import ProfileRepository
from src.user.schemas.picture import Picture
from src.user.services.blob import BlobService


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
        await self.blob_service.delete(picture_id)
