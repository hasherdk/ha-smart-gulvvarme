"""Manual valve override."""

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .client import Room, RoomUpdate
from .const import CONF_ENABLE_CONTROL
from .coordinator import BuildingEntry
from .room import RoomEntity, async_discover_rooms

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BuildingEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    if entry.options.get(CONF_ENABLE_CONTROL) is not True:
        return

    @callback
    def add_rooms(rooms: list[Room]) -> None:
        async_add_entities(
            ManualOverride(entry.runtime_data, room, "manual_override")
            for room in rooms
        )

    async_discover_rooms(hass, entry, add_rooms)


class ManualOverride(RoomEntity, SwitchEntity):
    _attr_translation_key = "manual_override"

    @property
    def is_on(self) -> bool:
        return self.room.manual_power.enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_update_room(
            self.room_id, RoomUpdate(manual_enabled=True)
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_update_room(
            self.room_id, RoomUpdate(manual_enabled=False)
        )
