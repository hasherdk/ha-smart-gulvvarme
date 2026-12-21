"""Decide whether a room write is currently allowed."""

from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntryState

if TYPE_CHECKING:
    from .coordinator import BuildingCoordinator


def may_write(
    coordinator: BuildingCoordinator, room_id: str, *, control_enabled: bool
) -> bool:
    """Every condition that must hold before a room update is sent.

    The control capability is resolved by the caller: today from the
    config entry options, later possibly verified against the service.
    """
    entry = coordinator.config_entry
    if entry is None:
        return False
    return (
        control_enabled
        and entry.state is ConfigEntryState.LOADED
        and entry.runtime_data is coordinator
        and entry.data is coordinator.entry_data
        and coordinator.last_update_success
        and coordinator.gateway.available is True
        and room_id in coordinator.data
    )
