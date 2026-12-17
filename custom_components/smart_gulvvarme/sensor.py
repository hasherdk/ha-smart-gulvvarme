"""Room measurements."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .client import Room
from .const import DOMAIN
from .coordinator import BuildingCoordinator, BuildingEntry

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BuildingEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        RoomTemperature(coordinator, room) for room in coordinator.data.values()
    )


class RoomTemperature(CoordinatorEntity[BuildingCoordinator], SensorEntity):
    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, coordinator: BuildingCoordinator, room: Room) -> None:
        super().__init__(coordinator)
        self.room_id = room.id
        identifier = f"{coordinator.building_id}:{room.id}"
        self._attr_unique_id = f"{identifier}:temperature"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, identifier)},
            name=f"Smart Gulvvarme {room.name or room.id}",
        )

    @property
    def available(self) -> bool:
        return super().available and self.room_id in self.coordinator.data

    @property
    def native_value(self) -> float | None:
        return self.coordinator.data[self.room_id].current_temperature
