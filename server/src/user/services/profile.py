from typing import Annotated
from uuid import UUID

from fastapi import Depends
from psycopg.errors import UniqueViolation

from src.auth.services.account import AccountService
from src.exceptions.business import AccountConflict, InvalidSession
from src.user.models.profile import Profile
from src.user.repository.profile import ProfileRepository
from src.user.schemas.profile import ProfileUpdate


class ProfileService:
    def __init__(
        self,
        profile_repository: Annotated[ProfileRepository, Depends()],
        account_service: Annotated[AccountService, Depends()],
    ) -> None:
        self.profile_repository = profile_repository
        self.account_service = account_service

    async def get(self, user_id: UUID) -> Profile:
        profile = await self.profile_repository.get(user_id)
        if profile is None:
            raise InvalidSession
        return profile

    async def update(self, user_id: UUID, update: ProfileUpdate) -> Profile:
        if not await self.profile_repository.lock(user_id):
            raise InvalidSession

        fields = update.model_dump(exclude_unset=True)
        email = fields.pop("email", None)
        if email is not None:
            email = email.lower()
            if email != (await self.get(user_id)).email:
                fields.update(email=email, email_verified_at=None)

        try:
            await self.profile_repository.update(user_id, fields)
        except UniqueViolation:
            raise AccountConflict from None

        if "email" in fields:
            await self.account_service.verify_new_email(user_id, fields["email"])

        profile = await self.get(user_id)
        await self.profile_repository.set_completion(
            user_id,
            all(
                (
                    profile.first_name,
                    profile.last_name,
                    profile.email,
                    profile.gender,
                    profile.sexual_preference,
                    profile.biography,
                )
            ),
        )
        return await self.get(user_id)
