"""Manual valve duty cycle selection."""

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE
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
        hass, entry, async_add_entities, ManualDutyCycle, "manual_duty_cycle"
    )


class ManualDutyCycle(RoomEntity, NumberEntity):
    _attr_translation_key = "manual_duty_cycle"
    _attr_mode = NumberMode.AUTO
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_native_unit_of_measurement = PERCENTAGE

    @property
    def native_value(self) -> float | None:
        return self.room.manual_power.percentage

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_update_room(
            self.room_id, RoomUpdate(manual_percentage=value)
        )
