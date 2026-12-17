"""Smart Gulvvarme API."""

import math
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import quote

from aiohttp import ClientError, ClientSession, ClientTimeout

PRESETS = ("none", "low", "medium", "high")
BUILDINGS = "https://api.smart-gulvvarme.dk/v1/buildings"


@dataclass(frozen=True)
class Building:
    id: str
    name: str | None
    never_connected: bool


@dataclass(frozen=True)
class Gateway:
    available: bool | None
    last_seen: datetime | None


@dataclass(frozen=True)
class Room:
    id: str
    name: str | None
    current_temperature: float | None
    current_humidity: float | None
    battery: float | None
    valve_duty_cycle: float | None
    signal_strength: float | None
    last_measurement: datetime | None
    target_temperature: float | None
    hvac_mode: str | None
    preset_mode: str | None
    preset_modes: tuple[str, ...]
    hvac_modes: tuple[str, ...]
    hvac_action: str | None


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
        data = await self._request("GET", BUILDINGS)
        return [
            Building(
                item["id"],
                item.get("name"),
                never_connected=item.get("available", True) is None,
            )
            for item in _records(data)
        ]

    async def gateway(self, building_id: str) -> Gateway:
        data = await self._request("GET", f"{BUILDINGS}/{quote(building_id, safe='')}")
        [item] = _records([data])
        available = item.get("available")
        if item["id"] != building_id or (
            available is not None and not isinstance(available, bool)
        ):
            raise ApiError
        return Gateway(available, _timestamp(item.get("last_seen")))

    async def rooms(self, building_id: str) -> list[Room]:
        data = await self._request(
            "GET", f"{BUILDINGS}/{quote(building_id, safe='')}/rooms"
        )
        return [_room(item) for item in _records(data)]

    async def update_room(
        self,
        building_id: str,
        room_id: str,
        *,
        target_temperature: float | None = None,
        hvac_mode: str | None = None,
        preset_mode: str | None = None,
    ) -> Room:
        changes: dict[str, float | str] = {}
        if target_temperature is not None:
            if _number(target_temperature) is None or not 7 <= target_temperature <= 35:
                raise ApiError
            changes["target_temperature"] = target_temperature
        if hvac_mode is not None:
            if hvac_mode not in ("heat", "off"):
                raise ApiError
            changes["hvac_mode"] = hvac_mode
        if preset_mode is not None:
            if preset_mode not in PRESETS:
                raise ApiError
            changes["preset_mode"] = preset_mode
        if not changes:
            raise ApiError
        url = (
            f"{BUILDINGS}/{quote(building_id, safe='')}/rooms/{quote(room_id, safe='')}"
        )
        result = await self._request("PATCH", url, changes)
        [item] = _records([result])
        if item["id"] != room_id or any(item.get(field) is None for field in changes):
            raise ApiError
        return _room(item)

    async def _request(
        self, method: str, url: str, changes: dict | None = None
    ) -> object:
        try:
            async with self._session.request(
                method,
                url,
                json=changes,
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


def _timestamp(value: object) -> datetime | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ApiError
    try:
        timestamp = datetime.fromisoformat(value)
        if timestamp.tzinfo is None:
            raise ApiError
        return timestamp.astimezone(UTC)
    except ValueError, OverflowError:
        raise ApiError from None


def _room(item: dict) -> Room:
    sensor = item.get("sensor")
    if sensor is None:
        sensor = {}
    else:
        _records([sensor])
    power = _number(item.get("power"))
    if power is not None and not 0 <= power <= 1:
        raise ApiError
    preset = item.get("preset_mode")
    presets = item.get("preset_modes", [])
    if preset is not None and preset not in PRESETS:
        raise ApiError
    if not isinstance(presets, list) or any(value not in PRESETS for value in presets):
        raise ApiError
    modes = item.get("hvac_modes", [])
    if not isinstance(modes, list) or any(
        value not in ("heat", "off") for value in modes
    ):
        raise ApiError
    mode, action = item.get("hvac_mode"), item.get("hvac_action")
    target = _number(item.get("target_temperature"))
    if mode not in (None, "heat", "off") or action not in (
        None,
        "idle",
        "heating",
        "off",
    ):
        raise ApiError
    if target is not None and not 7 <= target <= 35:
        raise ApiError
    return Room(
        target_temperature=target,
        preset_mode=preset,
        preset_modes=tuple(presets),
        hvac_mode=mode,
        hvac_modes=tuple(modes),
        hvac_action=action,
        id=item["id"],
        name=item.get("name"),
        current_temperature=_number(item.get("current_temperature")),
        current_humidity=_number(item.get("current_humidity")),
        signal_strength=_number(sensor.get("rssi")),
        last_measurement=_timestamp(sensor.get("timestamp")),
        battery=_number(sensor.get("batt")),
        valve_duty_cycle=power * 100 if power is not None else None,
    )
