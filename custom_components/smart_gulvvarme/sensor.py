"""Room measurements."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .client import Room
from .coordinator import BuildingCoordinator, BuildingEntry
from .gateway import GatewayEntity
from .room import RoomEntity, async_discover_rooms

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class RoomSensorDescription(SensorEntityDescription):
    value: Callable[[Room], float | datetime | None]


ROOM_SENSORS = (
    RoomSensorDescription(
        key="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value=lambda room: room.current_temperature,
    ),
    RoomSensorDescription(
        key="humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        value=lambda room: room.current_humidity,
    ),
    RoomSensorDescription(
        key="battery",
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        value=lambda room: room.battery,
    ),
    RoomSensorDescription(
        key="valve_duty_cycle",
        translation_key="valve_duty_cycle",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        value=lambda room: room.valve_duty_cycle,
    ),
    RoomSensorDescription(
        key="signal_strength",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value=lambda room: room.signal_strength,
    ),
    RoomSensorDescription(
        key="last_measurement",
        translation_key="last_measurement",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value=lambda room: room.last_measurement,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BuildingEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities([LastGatewayContact(coordinator)])

    @callback
    def add_rooms(rooms: list[Room]) -> None:
        async_add_entities(
            RoomSensor(coordinator, room, description)
            for room in rooms
            for description in ROOM_SENSORS
        )

    async_discover_rooms(hass, entry, add_rooms)


class RoomSensor(RoomEntity, SensorEntity):
    entity_description: RoomSensorDescription

    def __init__(
        self,
        coordinator: BuildingCoordinator,
        room: Room,
        description: RoomSensorDescription,
    ) -> None:
        self.entity_description = description
        super().__init__(coordinator, room, description.key)

    @property
    def native_value(self) -> float | datetime | None:
        return self.entity_description.value(self.room)


class LastGatewayContact(GatewayEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_translation_key = "last_gateway_contact"

    @property
    def native_value(self) -> datetime | None:
        return self.coordinator.gateway.last_seen
