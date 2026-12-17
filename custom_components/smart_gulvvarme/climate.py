"""Smart Gulvvarme thermostats."""

from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .client import Room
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
            Thermostat(entry.runtime_data, room, "thermostat") for room in rooms
        )

    async_discover_rooms(hass, entry, add_rooms)


class Thermostat(RoomEntity, ClimateEntity):
    _attr_name = None
    _attr_supported_features = ClimateEntityFeature.TARGET_TEMPERATURE
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = 7
    _attr_max_temp = 35

    @property
    def hvac_modes(self) -> list[HVACMode]:
        return [HVACMode.HEAT, HVACMode.OFF]

    @property
    def hvac_mode(self) -> HVACMode | None:
        return HVACMode(mode) if (mode := self.room.hvac_mode) else None

    @property
    def hvac_action(self) -> HVACAction | None:
        return HVACAction(action) if (action := self.room.hvac_action) else None

    @property
    def native_current_temperature(self) -> float | None:
        return self.room.current_temperature

    @property
    def current_humidity(self) -> float | None:
        return self.room.current_humidity

    @property
    def native_target_temperature(self) -> float | None:
        return self.room.target_temperature

    async def async_set_temperature(self, **kwargs: Any) -> None:
        await self.coordinator.async_update_room(
            self.room_id, target_temperature=kwargs[ATTR_TEMPERATURE]
        )
