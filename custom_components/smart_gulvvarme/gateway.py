"""Diagnostic entities for a building's gateway."""

from homeassistant.const import EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import BuildingCoordinator


class GatewayEntity(CoordinatorEntity[BuildingCoordinator]):
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: BuildingCoordinator) -> None:
        super().__init__(coordinator)
        identifier = coordinator.building_id
        self._attr_unique_id = f"{identifier}:{self.translation_key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, identifier)},
            name=f"Smart Gulvvarme {coordinator.building_name}",
        )
