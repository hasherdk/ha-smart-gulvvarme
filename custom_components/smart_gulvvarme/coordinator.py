"""Refresh a building's rooms together."""

import asyncio
import logging
from collections.abc import Awaitable
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import ApiError, AuthenticationError, Gateway, Room, SmartGulvvarmeClient
from .const import CONF_BUILDING_ID, CONF_ENABLE_CONTROL, DOMAIN

type BuildingEntry = ConfigEntry[BuildingCoordinator]


async def _fetch[T](request: Awaitable[T]) -> T | None:
    """Trigger reauthentication for rejected keys and isolate other request failures."""
    try:
        return await request
    except AuthenticationError:
        raise ConfigEntryAuthFailed from None
    except ApiError:
        return None


class BuildingCoordinator(DataUpdateCoordinator[dict[str, Room]]):
    def __init__(self, hass: HomeAssistant, entry: BuildingEntry) -> None:
        super().__init__(
            hass,
            logging.getLogger(__name__),
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(seconds=60),
        )
        self._entry = entry
        self._entry_data = entry.data
        self.building_id: str = entry.data[CONF_BUILDING_ID]
        self._room_prefix = f"{self.building_id}:"
        self._room_lock = asyncio.Lock()
        self.gateway: Gateway
        self.building_name = entry.title
        self.client = SmartGulvvarmeClient(
            async_get_clientsession(hass), entry.data[CONF_API_KEY]
        )

    def room_identifier(self, room_id: str) -> tuple[str, str]:
        return DOMAIN, self._room_prefix + room_id

    def is_missing_room(self, identifier: tuple[str, str]) -> bool:
        domain, value = identifier
        return (
            domain == DOMAIN
            and value.startswith(self._room_prefix)
            and value.removeprefix(self._room_prefix) not in self.data
        )

    async def _async_update_data(self) -> dict[str, Room]:
        async with self._room_lock:
            return await self._refresh_building()

    async def async_update_room(
        self,
        room_id: str,
        *,
        target_temperature: float | None = None,
        hvac_mode: str | None = None,
        preset_mode: str | None = None,
    ) -> None:
        """Serialize writes with polls without postponing the next scheduled read."""
        async with self._room_lock:
            try:
                if (
                    self._entry.options.get(CONF_ENABLE_CONTROL) is not True
                    or self._entry.state is not ConfigEntryState.LOADED
                    or self._entry.runtime_data is not self
                    or self._entry.data is not self._entry_data
                    or not self.last_update_success
                    or self.gateway.available is not True
                    or room_id not in self.data
                    or (
                        preset_mode is not None
                        and preset_mode not in self.data[room_id].preset_modes
                    )
                    or (
                        hvac_mode is not None
                        and hvac_mode not in self.data[room_id].hvac_modes
                    )
                ):
                    raise ApiError
                room = await self.client.update_room(
                    self.building_id,
                    room_id,
                    target_temperature=target_temperature,
                    hvac_mode=hvac_mode,
                    preset_mode=preset_mode,
                )
            except ApiError as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="write_denied"
                    if isinstance(err, AuthenticationError)
                    else "write_failed",
                ) from None
            self.data[room_id] = room
            self.async_update_listeners()

    async def _refresh_building(self) -> dict[str, Room]:
        gateway = await _fetch(self.client.gateway(self.building_id))
        rooms = await _fetch(self.client.rooms(self.building_id))

        if gateway is None:
            raise UpdateFailed("Unable to refresh gateway status")
        # Keep valid gateway data visible even if room readings fail.
        self.gateway = gateway
        self.rooms_available = rooms is not None
        return {room.id: room for room in rooms or []}
