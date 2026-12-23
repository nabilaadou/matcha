from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

HistoryKind = Literal["view", "like", "visited"]
AddKind = Literal["like", "block", "report"]
RemoveKind = Literal["like", "block"]


@dataclass
class ActivityEntry:
    id: UUID
    username: str | None
    first_name: str | None
    last_name: str | None
    happened_at: datetime
