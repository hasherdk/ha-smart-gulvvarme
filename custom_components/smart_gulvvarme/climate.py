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

from .client import MAX_TARGET, MIN_TARGET, Room, RoomUpdate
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
    _attr_translation_key = "thermostat"
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = MIN_TARGET
    _attr_max_temp = MAX_TARGET

    @property
    def supported_features(self) -> ClimateEntityFeature:
        features = ClimateEntityFeature.TARGET_TEMPERATURE
        if HVACMode.HEAT in self.hvac_modes:
            features |= ClimateEntityFeature.TURN_ON
        if HVACMode.OFF in self.hvac_modes:
            features |= ClimateEntityFeature.TURN_OFF
        if self.preset_modes:
            features |= ClimateEntityFeature.PRESET_MODE
        return features

    @property
    def preset_modes(self) -> list[str]:
        return list(self.room.preset_modes) if self.available else []

    @property
    def preset_mode(self) -> str | None:
        return self.room.preset_mode

    @property
    def hvac_modes(self) -> list[HVACMode]:
        if not self.available:
            return []
        return [HVACMode(mode) for mode in self.room.hvac_modes]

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
            self.room_id,
            RoomUpdate(
                target_temperature=kwargs[ATTR_TEMPERATURE],
                hvac_mode=kwargs.get("hvac_mode"),
            ),
        )

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        await self.coordinator.async_update_room(
            self.room_id, RoomUpdate(hvac_mode=hvac_mode)
        )

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        await self.coordinator.async_update_room(
            self.room_id, RoomUpdate(preset_mode=preset_mode)
        )
