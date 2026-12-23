from typing import Annotated
from uuid import UUID

from azure.core.credentials import AzureNamedKeyCredential
from azure.core.exceptions import AzureError, ResourceExistsError, ResourceNotFoundError
from azure.storage.blob import ContentSettings
from azure.storage.blob.aio import ContainerClient
from fastapi import Depends

from src.core.settings import Settings, get_settings
from src.exceptions.business import PictureNotFound, StorageUnavailable


class BlobService:
    def __init__(self, settings: Annotated[Settings, Depends(get_settings)]) -> None:
        self.settings = settings
        prefix = settings.blob_picture_prefix.strip().strip("/")
        self.picture_prefix = f"{prefix}/" if prefix else ""

    def _container(self) -> ContainerClient:
        return ContainerClient(
            self.settings.blob_endpoint,
            self.settings.blob_container,
            credential=AzureNamedKeyCredential(self.settings.azurite_account, self.settings.azurite_key.get_secret_value()),
            api_version="2023-11-03",
            retry_total=2,
        )

    async def upload(self, picture_id: UUID, image: bytes) -> None:
        try:
            async with self._container() as container:
                try:
                    await container.create_container()
                except ResourceExistsError:
                    pass
                await container.upload_blob(
                    f"{self.picture_prefix}{picture_id}.webp", image, content_settings=ContentSettings(content_type="image/webp")
                )
        except AzureError:
            raise StorageUnavailable from None

    async def read(self, picture_id: UUID) -> bytes:
        try:
            async with self._container() as container:
                stream = await container.download_blob(f"{self.picture_prefix}{picture_id}.webp")
                return await stream.readall()
        except ResourceNotFoundError:
            raise PictureNotFound from None
        except AzureError:
            raise StorageUnavailable from None

    async def delete(self, picture_id: UUID) -> None:
        try:
            async with self._container() as container:
                await container.delete_blob(f"{self.picture_prefix}{picture_id}.webp")
        except ResourceNotFoundError:
            return
        except AzureError:
            raise StorageUnavailable from None
