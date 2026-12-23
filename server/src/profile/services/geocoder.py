import asyncio
from typing import Annotated

from aiohttp import ClientError, ClientSession, ClientTimeout
from fastapi import Depends

from src.core.settings import Settings, get_settings
from src.exceptions.business import GeocodingUnavailable, GeocodingUnconfigured, NoCityFound


class GeocoderService:
    def __init__(self, settings: Annotated[Settings, Depends(get_settings)]) -> None:
        self.settings = settings

    async def get_city(self, latitude: float, longitude: float) -> str:
        token = self.settings.locationiq_token
        params = {
            "key": token.get_secret_value(),
            "lat": latitude,
            "lon": longitude,
            "format": "json",
            "accept-language": "en",
            "addressdetails": 1,
        }
        try:
            async with ClientSession(timeout=ClientTimeout(total=8)) as client:
                async with client.get(
                    "https://eu1.locationiq.com/v1/reverse", params=params, allow_redirects=False
                ) as response:
                    if response.status == 404:
                        raise NoCityFound
                    if response.status != 200:
                        raise GeocodingUnavailable
                    result = await response.json()
        except (ClientError, asyncio.TimeoutError, ValueError):
            raise GeocodingUnavailable from None

        address = result.get("address") if isinstance(result, dict) else None
        if not isinstance(address, dict) or not address.get("country"):
            raise NoCityFound
        for field in ("city", "town", "village", "municipality", "hamlet"):
            if address.get(field):
                return f"{address[field]}, {address['country']}"
        raise NoCityFound
