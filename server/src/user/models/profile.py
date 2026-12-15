from dataclasses import dataclass
from datetime import datetime


@dataclass
class Profile:
    first_name: str | None
    last_name: str | None
    email: str | None
    email_verified_at: datetime | None
    gender: str | None
    sexual_preference: str
    biography: str | None
    profile_completed_at: datetime | None
