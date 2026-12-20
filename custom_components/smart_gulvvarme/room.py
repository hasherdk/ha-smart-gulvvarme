"""Shared room discovery and device identity."""

from collections.abc import Callable

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .client import Room
from .const import CONF_ENABLE_CONTROL
from .coordinator import BuildingCoordinator, BuildingEntry


@callback
def async_discover_rooms(
    hass: HomeAssistant, entry: BuildingEntry, add_rooms: Callable[[list[Room]], None]
) -> None:
    coordinator = entry.runtime_data
    devices = dr.async_get(hass)
    known: set[str] = set()

    @callback
    def discover_rooms(*, initial: bool = False) -> None:
        new_rooms = []
        for room in coordinator.data.values():
            identifier = coordinator.room_identifier(room.id)
            device = devices.async_get_device_by_identifier(identifier, entry.entry_id)
            if room.id not in known or device is None:
                new_rooms.append(room)
                known.add(room.id)
            elif device.name != (name := _room_name(room)):
                devices.async_update_device(device.id, name=name)

        if new_rooms:
            if initial:
                add_rooms(new_rooms)
            else:
                # Let every platform see a removed device before any recreates it.
                hass.loop.call_soon(add_rooms, new_rooms)

    discover_rooms(initial=True)
    entry.async_on_unload(coordinator.async_add_listener(discover_rooms))


def _room_name(room: Room) -> str:
    return room.name or room.id


class RoomEntity(CoordinatorEntity[BuildingCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: BuildingCoordinator, room: Room, key: str) -> None:
        super().__init__(coordinator)
        self.room_id = room.id
        identifier = coordinator.room_identifier(room.id)
        self._attr_unique_id = f"{identifier[1]}:{key}"
        self._attr_device_info = dr.DeviceInfo(
            identifiers={identifier},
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
    def room(self) -> Room:
        return self.coordinator.data[self.room_id]


@callback
def async_discover_controls(
    hass: HomeAssistant,
    entry: BuildingEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    entity_type: type[RoomEntity],
    key: str,
) -> None:
    if entry.options.get(CONF_ENABLE_CONTROL) is not True:
        return

    @callback
    def add_rooms(rooms: list[Room]) -> None:
        async_add_entities(entity_type(entry.runtime_data, room, key) for room in rooms)

    async_discover_rooms(hass, entry, add_rooms)
