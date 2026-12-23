from uuid import UUID

from pydantic import BaseModel, computed_field


class Picture(BaseModel):
    id: UUID
    is_profile_picture: bool

    @computed_field
    @property
    def url(self) -> str:
        return f"/users/me/pictures/{self.id}"
