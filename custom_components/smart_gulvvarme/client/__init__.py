"""Read-only Smart Gulvvarme API."""

from dataclasses import dataclass

from aiohttp import ClientError, ClientSession, ClientTimeout

BUILDINGS = "https://api.smart-gulvvarme.dk/v1/buildings"


@dataclass(frozen=True)
class Building:
    id: str
    name: str | None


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
        if not isinstance(data, list):
            raise ApiError
        buildings = []
        for item in data:
            if not isinstance(item, dict):
                raise ApiError
            identifier, name = item.get("id"), item.get("name")
            if (
                not isinstance(identifier, str)
                or not identifier.strip()
                or (name is not None and not isinstance(name, str))
            ):
                raise ApiError
            buildings.append(Building(identifier, name))
        return buildings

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
