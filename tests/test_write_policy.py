"""Room write permission policy in isolation, one condition at a time."""

from typing import cast
from unittest.mock import Mock

import pytest
from homeassistant.config_entries import ConfigEntryState

from custom_components.smart_gulvvarme.client import Gateway
from custom_components.smart_gulvvarme.coordinator import BuildingCoordinator
from custom_components.smart_gulvvarme.write_policy import may_write

ROOM = "room-a"


def make_coordinator(**overrides: object) -> BuildingCoordinator:
    """A coordinator whose every write condition holds, minus the overrides."""
    coordinator = Mock(spec=BuildingCoordinator)
    data = {"api_key": "key", "building_id": "house-a"}
    entry = Mock()
    entry.state = ConfigEntryState.LOADED
    entry.runtime_data = coordinator
    entry.data = data
    coordinator.config_entry = entry
    coordinator.entry_data = data
    coordinator.last_update_success = True
    coordinator.gateway = Gateway(available=True, last_seen=None)
    coordinator.data = {ROOM: Mock()}
    for name, value in overrides.items():
        setattr(coordinator, name, value)
    return coordinator


def entry_of(coordinator: BuildingCoordinator) -> Mock:
    entry = coordinator.config_entry
    assert entry is not None
    return cast(Mock, entry)


def test_write_allowed_when_everything_holds() -> None:
    assert may_write(make_coordinator(), ROOM, control_enabled=True) is True


def test_control_disabled() -> None:
    assert may_write(make_coordinator(), ROOM, control_enabled=False) is False


def test_entry_not_loaded() -> None:
    coordinator = make_coordinator()
    entry_of(coordinator).state = ConfigEntryState.SETUP_IN_PROGRESS
    assert may_write(coordinator, ROOM, control_enabled=True) is False


def test_stale_coordinator_after_reload() -> None:
    coordinator = make_coordinator()
    entry_of(coordinator).runtime_data = Mock()
    assert may_write(coordinator, ROOM, control_enabled=True) is False


def test_entry_data_replaced() -> None:
    coordinator = make_coordinator()
    entry_of(coordinator).data = {"api_key": "rotated"}
    assert may_write(coordinator, ROOM, control_enabled=True) is False


def test_last_update_failed() -> None:
    coordinator = make_coordinator(last_update_success=False)
    assert may_write(coordinator, ROOM, control_enabled=True) is False


@pytest.mark.parametrize("available", [False, None])
def test_gateway_unavailable(available: bool | None) -> None:
    coordinator = make_coordinator()
    coordinator.gateway = Gateway(available=available, last_seen=None)
    assert may_write(coordinator, ROOM, control_enabled=True) is False


def test_unknown_room() -> None:
    assert may_write(make_coordinator(), "room-b", control_enabled=True) is False


def test_coordinator_without_config_entry() -> None:
    coordinator = make_coordinator()
    coordinator.config_entry = None
    assert may_write(coordinator, ROOM, control_enabled=True) is False
