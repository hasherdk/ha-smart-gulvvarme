"""Manual valve override."""

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .client import RoomUpdate
from .coordinator import BuildingEntry
from .room import RoomEntity, async_discover_controls

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BuildingEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_discover_controls(
        hass, entry, async_add_entities, ManualOverride, "manual_override"
    )


class ManualOverride(RoomEntity, SwitchEntity):
    _attr_translation_key = "manual_override"

    @property
    def is_on(self) -> bool | None:
        return self.room.manual_power.enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_update_room(
            self.room_id, RoomUpdate(manual_enabled=True)
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_update_room(
            self.room_id, RoomUpdate(manual_enabled=False)
        )
