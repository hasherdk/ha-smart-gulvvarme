"""Smart Gulvvarme integration."""

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntry

from .const import DOMAIN
from .coordinator import BuildingCoordinator, BuildingEntry

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: BuildingEntry) -> bool:
    """Load a building."""
    coordinator = BuildingCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: BuildingEntry) -> bool:
    """Unload a building."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: BuildingEntry, device: DeviceEntry
) -> bool:
    """Allow explicit removal only for rooms absent from a successful refresh."""
    if entry.state is not ConfigEntryState.LOADED:
        return False

    coordinator = entry.runtime_data
    prefix = f"{coordinator.building_id}:"
    return (
        coordinator.last_update_success
        and coordinator.rooms_available
        and any(
            domain == DOMAIN
            and identifier.startswith(prefix)
            and identifier.removeprefix(prefix) not in coordinator.data
            for domain, identifier in device.identifiers
        )
    )
