"""Read-only Smart Gulvvarme API."""

import math
from dataclasses import dataclass
from urllib.parse import quote

from aiohttp import ClientError, ClientSession, ClientTimeout

BUILDINGS = "https://api.smart-gulvvarme.dk/v1/buildings"


@dataclass(frozen=True)
class Building:
    id: str
    name: str | None


@dataclass(frozen=True)
class Room:
    id: str
    name: str | None
    current_temperature: float | None


class ApiError(Exception):
    """Cloud request failed."""


class AuthenticationError(ApiError):
    """Missing or insufficient credentials."""


class SmartGulvvarmeClient:
    def __init__(self, session: ClientSession, api_key: str) -> None:
        self._session = session
        self._api_key = api_key

    async def buildings(self) -> list[Building]:
        """Discover buildings visible to the key."""
        data = await self._get(BUILDINGS)
        return [Building(item["id"], item.get("name")) for item in _records(data)]

    async def rooms(self, building_id: str) -> list[Room]:
        data = await self._get(f"{BUILDINGS}/{quote(building_id, safe='')}/rooms")
        return [
            Room(item["id"], item.get("name"), _number(item.get("current_temperature")))
            for item in _records(data)
        ]

    async def _get(self, url: str) -> object:
        try:
            async with self._session.get(
                url,
                headers={"x-api-key": self._api_key},
                allow_redirects=False,
                timeout=ClientTimeout(total=15),
            ) as response:
                if response.status in (401, 403):
                    raise AuthenticationError
                if response.status != 200:
                    raise ApiError
                return await response.json()
        except ClientError, TimeoutError, ValueError:
            raise ApiError from None


def _records(data: object) -> list[dict]:
    if not isinstance(data, list):
        raise ApiError
    seen: set[str] = set()
    for item in data:
        if not isinstance(item, dict):
            raise ApiError
        identifier, name = item.get("id"), item.get("name")
        if (
            not isinstance(identifier, str)
            or not identifier.strip()
            or identifier in seen
            or (name is not None and not isinstance(name, str))
        ):
            raise ApiError
        seen.add(identifier)
    return data


def _number(value: object) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ApiError
    if isinstance(value, float) and not math.isfinite(value):
        raise ApiError
    return value
