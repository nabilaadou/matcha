from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

LocationSource = Literal["browser", "manual"]


class LocationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: LocationSource
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    accuracy_m: float | None = Field(default=None, ge=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def validate_accuracy_source(self):
        if self.source == "manual" and self.accuracy_m is not None:
            raise ValueError("Accuracy is only available for device locations")
        return self


class Location(BaseModel):
    source: LocationSource
    name: str | None
    latitude: float
    longitude: float
    accuracy_m: float | None = None
    gps_consent_at: datetime | None = None
