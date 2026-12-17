"""Refresh a building's rooms together."""

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import ApiError, AuthenticationError, Gateway, Room, SmartGulvvarmeClient
from .const import CONF_BUILDING_ID, DOMAIN

type BuildingEntry = ConfigEntry[BuildingCoordinator]


class BuildingCoordinator(DataUpdateCoordinator[dict[str, Room]]):
    def __init__(self, hass: HomeAssistant, entry: BuildingEntry) -> None:
        super().__init__(
            hass,
            logging.getLogger(__name__),
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(seconds=60),
        )
        self.building_id: str = entry.data[CONF_BUILDING_ID]
        self.gateway: Gateway
        self.building_name = entry.title
        self.client = SmartGulvvarmeClient(
            async_get_clientsession(hass), entry.data[CONF_API_KEY]
        )

    async def _async_update_data(self) -> dict[str, Room]:
        try:
            gateway = await self.client.gateway(self.building_id)
        except AuthenticationError:
            raise ConfigEntryAuthFailed from None
        except ApiError:
            gateway = None

        try:
            rooms = await self.client.rooms(self.building_id)
        except AuthenticationError:
            raise ConfigEntryAuthFailed from None
        except ApiError:
            # Keep valid gateway data visible even if room readings fail.
            rooms = None

        if gateway is None:
            raise UpdateFailed("Unable to refresh gateway status")
        self.gateway = gateway
        self.rooms_available = rooms is not None
        return {room.id: room for room in rooms or []}
