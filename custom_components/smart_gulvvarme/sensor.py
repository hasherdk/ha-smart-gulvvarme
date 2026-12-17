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
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .client import Room
from .const import DOMAIN
from .coordinator import BuildingCoordinator, BuildingEntry
from .gateway import GatewayEntity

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
    devices = dr.async_get(hass)
    known: set[str] = set()

    @callback
    def discover_rooms() -> None:
        new_rooms = []
        for room in coordinator.data.values():
            identifier = (DOMAIN, f"{coordinator.building_id}:{room.id}")
            device = devices.async_get_device_by_identifier(identifier, entry.entry_id)
            if room.id not in known or device is None:
                new_rooms.append(room)
                known.add(room.id)
            elif device.name != (name := _room_name(room)):
                devices.async_update_device(device.id, name=name)

        if new_rooms:
            async_add_entities(
                RoomSensor(coordinator, room, description)
                for room in new_rooms
                for description in ROOM_SENSORS
            )

    discover_rooms()
    entry.async_on_unload(coordinator.async_add_listener(discover_rooms))


def _room_name(room: Room) -> str:
    return f"Smart Gulvvarme {room.name or room.id}"


class RoomSensor(CoordinatorEntity[BuildingCoordinator], SensorEntity):
    _attr_has_entity_name = True
    entity_description: RoomSensorDescription

    def __init__(
        self,
        coordinator: BuildingCoordinator,
        room: Room,
        description: RoomSensorDescription,
    ) -> None:
        self.entity_description = description
        super().__init__(coordinator)
        self.room_id = room.id
        identifier = f"{coordinator.building_id}:{room.id}"
        self._attr_unique_id = f"{identifier}:{description.key}"
        self._attr_device_info = dr.DeviceInfo(
            identifiers={(DOMAIN, identifier)},
            name=_room_name(room),
        )

    @property
    def available(self) -> bool:
        return (
            super().available
            and self.coordinator.gateway.available is True
            and self.room_id in self.coordinator.data
        )

    @property
    def native_value(self) -> float | datetime | None:
        return self.entity_description.value(self.coordinator.data[self.room_id])


class LastGatewayContact(GatewayEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_translation_key = "last_gateway_contact"

    @property
    def native_value(self) -> datetime | None:
        return self.coordinator.gateway.last_seen
