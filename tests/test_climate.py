"""Climate actions against the simulated Smart Gulvvarme service."""

from types import MappingProxyType

import pytest
from aioresponses import aioresponses
from homeassistant.config_entries import SOURCE_USER, ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from yarl import URL

from .helpers import BUILDING, HOME, KEY, KITCHEN, ROOMS, advance

CLIMATE = "climate.smart_gulvvarme_kitchen"
ROOM_URL = f"{ROOMS}/room-a"
CONTROLLED = {
    **KITCHEN,
    "current_humidity": 47.5,
    "target_temperature": 21.5,
    "hvac_mode": "heat",
    "hvac_modes": ["heat", "off"],
    "hvac_action": "heating",
}


@pytest.fixture
async def controlled(hass: HomeAssistant, write_api: aioresponses) -> ConfigEntry:
    write_api.get(BUILDING, payload=HOME, repeat=True)
    write_api.get(ROOMS, payload=[CONTROLLED])
    entry = ConfigEntry(
        domain="smart_gulvvarme",
        title="Home",
        unique_id="house-a",
        data={"api_key": KEY, "building_id": "house-a"},
        version=1,
        minor_version=1,
        source=SOURCE_USER,
        options={"enable_control": True},
        discovery_keys=MappingProxyType({}),
        subentries_data=None,
    )
    await hass.config_entries.async_add(entry)
    assert entry.state is ConfigEntryState.LOADED
    assert all(method == "GET" for method, url in write_api.requests)
    return entry


async def test_thermostat(hass: HomeAssistant, controlled: ConfigEntry) -> None:
    state = hass.states.get(CLIMATE)
    assert state and state.state == "heat"
    assert state.attributes["current_temperature"] == 21.4
    assert state.attributes["current_humidity"] == 47.5
    assert state.attributes["temperature"] == 21.5
    assert state.attributes["hvac_action"] == "heating"
    assert state.attributes["min_temp"] == 7
    assert state.attributes["max_temp"] == 35


async def set_target(hass: HomeAssistant, value: float) -> None:
    await hass.services.async_call(
        "climate",
        "set_temperature",
        {"entity_id": CLIMATE, "temperature": value},
        blocking=True,
    )


@pytest.mark.parametrize("value", [7, 21.5, 35])
async def test_set_target(
    hass: HomeAssistant, controlled: ConfigEntry, write_api: aioresponses, value: float
) -> None:
    write_api.patch(ROOM_URL, payload={**CONTROLLED, "target_temperature": 22})
    await set_target(hass, value)
    [request] = write_api.requests["PATCH", URL(ROOM_URL)]
    assert request.kwargs["json"] == {"target_temperature": value}
    assert request.kwargs["headers"]["x-api-key"] == KEY
    state = hass.states.get(CLIMATE)
    assert state and state.attributes["temperature"] == 22
    write_api.get(ROOMS, payload=[{**CONTROLLED, "target_temperature": 20}])
    await advance(hass, 62)
    state = hass.states.get(CLIMATE)
    assert state and state.attributes["temperature"] == 20


@pytest.mark.parametrize("status", [401, 403, 500, 200])
async def test_unconfirmed_write(
    hass: HomeAssistant, controlled: ConfigEntry, write_api: aioresponses, status: int
) -> None:
    write_api.patch(
        ROOM_URL,
        status=status,
        payload={**CONTROLLED, "id": "another", "target_temperature": 25},
    )
    with pytest.raises(HomeAssistantError) as error:
        await set_target(hass, 25)
    assert error.value.translation_key == (
        "write_denied" if status in (401, 403) else "write_failed"
    )
    state = hass.states.get(CLIMATE)
    assert state and state.attributes["temperature"] == 21.5
    write_api.get(ROOMS, payload=[{**CONTROLLED, "target_temperature": 23}])
    await advance(hass, 62)
    state = hass.states.get(CLIMATE)
    assert state and state.attributes["temperature"] == 23
    assert len(write_api.requests["PATCH", URL(ROOM_URL)]) == 1
    assert not hass.config_entries.flow.async_progress()


@pytest.mark.parametrize("value", [6.9, 35.1])
async def test_out_of_range(
    hass: HomeAssistant, controlled: ConfigEntry, write_api: aioresponses, value: float
) -> None:
    with pytest.raises(ServiceValidationError):
        await set_target(hass, value)
    assert ("PATCH", URL(ROOM_URL)) not in write_api.requests
