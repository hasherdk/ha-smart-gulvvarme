"""Smart Gulvvarme API."""

import math
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from urllib.parse import quote

from aiohttp import ClientError, ClientSession, ClientTimeout

MIN_TARGET = 7
MAX_TARGET = 35
HVAC_MODES = ("heat", "off")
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
class ManualPower:
    enabled: bool | None
    power: float | None

    @property
    def percentage(self) -> int | None:
        if self.power is None:
            return None
        # An override at exactly 0% turns heating off. Show positive
        # overrides as at least 1% so rounding never makes them look off.
        minimum = 1 if self.power > 0 else 0
        return max(minimum, round(self.power * 100))


@dataclass(frozen=True)
class Room:
    manual_power: ManualPower
    id: str
    name: str | None
    current_temperature: float | None
    current_humidity: float | None
    sensor_id: str | None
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


class MissingSelection(ApiError):
    """Enabling override requires a confirmed duty cycle."""


class UnknownOverride(ApiError):
    """Selecting a duty cycle requires a confirmed override state."""


class AuthenticationError(ApiError):
    """Missing or insufficient credentials."""


@dataclass(frozen=True, kw_only=True)
class RoomUpdate:
    target_temperature: float | None = None
    hvac_mode: str | None = None
    preset_mode: str | None = None
    manual_enabled: bool | None = None
    manual_percentage: float | None = None

    def changes_for(self, room: Room) -> dict[str, object]:
        changes: dict[str, object] = {}
        if self.manual_percentage is not None:
            percentage = _number(self.manual_percentage)
            if percentage is None or not (
                0 <= percentage <= 100 and percentage.is_integer()
            ):
                raise ApiError
            if room.manual_power.enabled is None:
                raise UnknownOverride
            changes["manual_power"] = {
                "enabled": room.manual_power.enabled,
                "power": percentage / 100,
            }
        elif self.manual_enabled is not None:
            manual: dict[str, bool | float] = {"enabled": self.manual_enabled}
            if room.manual_power.power is not None:
                manual["power"] = room.manual_power.power
            elif self.manual_enabled:
                raise MissingSelection
            changes["manual_power"] = manual
        if self.target_temperature is not None:
            _target(self.target_temperature)
            changes["target_temperature"] = self.target_temperature
        if self.hvac_mode is not None:
            if "manual_power" in changes or self.hvac_mode not in room.hvac_modes:
                raise ApiError
            changes["hvac_mode"] = self.hvac_mode
        if self.preset_mode is not None:
            if self.preset_mode not in room.preset_modes:
                raise ApiError
            changes["preset_mode"] = self.preset_mode
        if not changes:
            raise ApiError
        return changes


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
        room: Room,
        update: RoomUpdate,
    ) -> Room:
        changes = update.changes_for(room)
        url = (
            f"{BUILDINGS}/{quote(building_id, safe='')}/rooms/{quote(room.id, safe='')}"
        )
        result = await self._request("PATCH", url, changes)
        [item] = _records([result])
        if item["id"] != room.id:
            raise ApiError
        for field in changes:
            if field == "manual_power":
                if field not in item:
                    raise ApiError
                manual = item[field]
                if manual is not None and (
                    not isinstance(manual, dict)
                    or not {"enabled", "power"}.intersection(manual)
                ):
                    raise ApiError
            elif item.get(field) is None:
                raise ApiError
        return _confirmed_room(room, item, update)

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


def _target(value: object) -> float | None:
    target = _number(value)
    if target is not None and not MIN_TARGET <= target <= MAX_TARGET:
        raise ApiError
    return target


def _room(item: dict) -> Room:
    sensor = item.get("sensor")
    if sensor is None:
        sensor = {}
    else:
        _records([sensor])
    sensor_id = sensor.get("id", item.get("sensor_id"))
    if sensor_id is not None and not isinstance(sensor_id, str):
        raise ApiError
    power = _number(item.get("power"))
    if power is not None and not 0 <= power <= 1:
        raise ApiError
    manual = item.get("manual_power")
    if manual is None:
        manual = {}
    if not isinstance(manual, dict):
        raise ApiError
    enabled = manual.get("enabled")
    selected = _number(manual.get("power"))
    if enabled is not None and not isinstance(enabled, bool):
        raise ApiError
    if selected is not None and not 0 <= selected <= 1:
        raise ApiError
    preset = item.get("preset_mode")
    presets = item.get("preset_modes", [])
    if preset is not None and preset not in PRESETS:
        raise ApiError
    if not isinstance(presets, list) or any(value not in PRESETS for value in presets):
        raise ApiError
    modes = item.get("hvac_modes", [])
    if not isinstance(modes, list) or any(value not in HVAC_MODES for value in modes):
        raise ApiError
    mode, action = item.get("hvac_mode"), item.get("hvac_action")
    target = _target(item.get("target_temperature"))
    if mode not in (None, *HVAC_MODES) or action not in (
        None,
        "idle",
        "heating",
        "off",
    ):
        raise ApiError
    if mode == "off" and action != "off":
        action = None
    return Room(
        manual_power=ManualPower(enabled, selected),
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
        sensor_id=sensor_id,
        signal_strength=_number(sensor.get("rssi")),
        last_measurement=_timestamp(sensor.get("timestamp")),
        battery=_number(sensor.get("batt")),
        valve_duty_cycle=power * 100 if power is not None else None,
    )


def _confirmed_room(previous: Room, item: dict, update: RoomUpdate) -> Room:
    """Apply only fields present in a validated PATCH response, including nulls."""
    mode_changed = "hvac_mode" in item and item["hvac_mode"] != previous.hvac_mode
    if update.hvac_mode is not None or mode_changed:
        item.setdefault("manual_power", None)
    elif isinstance(manual := item.get("manual_power"), dict):
        prior = previous.manual_power
        enabled = manual.get("enabled")
        if "enabled" not in manual and update.manual_enabled is None:
            enabled = prior.enabled
        power = manual.get("power")
        if (
            "power" not in manual
            and update.manual_percentage is None
            and update.manual_enabled is None
            and enabled == prior.enabled
        ):
            power = prior.power
        item["manual_power"] = {"enabled": enabled, "power": power}
    confirmed = _room(item)
    preserved = {
        field: getattr(previous, field)
        for field in (
            "manual_power",
            "name",
            "current_temperature",
            "current_humidity",
            "target_temperature",
            "hvac_mode",
            "hvac_modes",
            "hvac_action",
            "preset_mode",
            "preset_modes",
        )
        if field not in item
    }
    # Preparing a percentage while automatic leaves heating unaffected.
    if update.manual_enabled is not None or (
        update.manual_percentage is not None and previous.manual_power.enabled
    ):
        preserved.pop("hvac_mode", None)
        preserved.pop("hvac_action", None)
    elif mode_changed:
        preserved.pop("hvac_action", None)
    if "power" not in item:
        preserved["valve_duty_cycle"] = previous.valve_duty_cycle

    sensor = item.get("sensor", {})
    if "sensor" not in item and "sensor_id" not in item:
        preserved["sensor_id"] = previous.sensor_id
    if (
        sensor is not None
        and preserved.get("sensor_id", confirmed.sensor_id) == previous.sensor_id
    ):
        if "batt" not in sensor:
            preserved["battery"] = previous.battery
        if "rssi" not in sensor:
            preserved["signal_strength"] = previous.signal_strength
        if "timestamp" not in sensor:
            preserved["last_measurement"] = previous.last_measurement
    return replace(confirmed, **preserved)
