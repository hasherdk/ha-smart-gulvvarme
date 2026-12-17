"""Climate actions against the simulated Smart Gulvvarme service."""

import asyncio
from types import MappingProxyType

import pytest
from aioresponses import CallbackResult, aioresponses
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
    "preset_mode": "low",
    "preset_modes": ["none", "low", "medium", "high"],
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


async def test_disable_discards_waiting_command(
    hass: HomeAssistant, controlled: ConfigEntry, write_api: aioresponses
) -> None:
    started = asyncio.Event()
    release = asyncio.Event()

    async def delayed_response(*args: object, **kwargs: object) -> CallbackResult:
        started.set()
        await release.wait()
        return CallbackResult(payload=CONTROLLED)

    write_api.patch(ROOM_URL, callback=delayed_response, repeat=True)
    write_api.get(ROOMS, payload=[CONTROLLED])
    first = asyncio.create_task(set_target(hass, 20))
    await asyncio.wait_for(started.wait(), 2)
    queued = asyncio.create_task(set_target(hass, 23))
    await asyncio.sleep(0)
    flow = hass.config_entries.options
    result = await flow.async_init(controlled.entry_id)
    await flow.async_configure(result["flow_id"], {"enable_control": False})
    release.set()
    await first
    with pytest.raises(HomeAssistantError):
        await queued
    await hass.async_block_till_done()
    assert len(write_api.requests["PATCH", URL(ROOM_URL)]) == 1


async def test_read_only_key_replaced_after_denial(
    hass: HomeAssistant, write_api: aioresponses
) -> None:
    from homeassistant.config_entries import SOURCE_RECONFIGURE

    from .helpers import BUILDINGS

    write_api.get(BUILDINGS, payload=[HOME], repeat=True)
    write_api.get(BUILDING, payload=HOME, repeat=True)
    write_api.get(ROOMS, payload=[CONTROLLED], repeat=True)
    flow = hass.config_entries.flow
    result = await flow.async_init(
        "smart_gulvvarme",
        context={"source": SOURCE_USER},
        data={"api_key": "read-only"},
    )
    await hass.async_block_till_done()
    entry = result["result"]
    assert hass.states.get(CLIMATE) is None
    options = hass.config_entries.options
    result = await options.async_init(entry.entry_id)
    await options.async_configure(result["flow_id"], {"enable_control": True})
    await hass.async_block_till_done()
    assert all(method == "GET" for method, url in write_api.requests)

    write_api.patch(ROOM_URL, status=403)
    with pytest.raises(HomeAssistantError) as error:
        await set_target(hass, 20)
    assert error.value.translation_key == "write_denied"
    result = await flow.async_init(
        entry.domain,
        context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
    )
    await flow.async_configure(result["flow_id"], {"api_key": KEY})
    await hass.async_block_till_done()
    assert len(write_api.requests["PATCH", URL(ROOM_URL)]) == 1
    write_api.patch(ROOM_URL, payload={**CONTROLLED, "target_temperature": 22})
    await set_target(hass, 22)
    denied, accepted = write_api.requests["PATCH", URL(ROOM_URL)]
    assert denied.kwargs["headers"]["x-api-key"] == "read-only"
    assert accepted.kwargs["headers"]["x-api-key"] == KEY
    state = hass.states.get(CLIMATE)
    assert state and state.attributes["temperature"] == 22


@pytest.mark.parametrize("status", [200, 500])
async def test_room_loss_and_recovery(
    hass: HomeAssistant, controlled: ConfigEntry, write_api: aioresponses, status: int
) -> None:
    write_api.get(ROOMS, payload=[], status=status)
    await advance(hass, 62)
    state = hass.states.get(CLIMATE)
    assert state and state.state == "unavailable"
    await set_target(hass, 22)
    write_api.get(ROOMS, payload=[{**CONTROLLED, "hvac_mode": "off"}])
    await advance(hass, 125)
    state = hass.states.get(CLIMATE)
    assert state and state.state == "off"
    assert hass.states.async_entity_ids("climate") == [CLIMATE]
    assert ("PATCH", URL(ROOM_URL)) not in write_api.requests


async def test_partial_confirmation(
    hass: HomeAssistant, controlled: ConfigEntry, write_api: aioresponses
) -> None:
    write_api.get(ROOMS, payload=[{**CONTROLLED, "sensor": {"id": "a", "batt": 91}}])
    await advance(hass, 62)
    write_api.patch(ROOM_URL, payload={"id": "room-a", "target_temperature": 22})
    await set_target(hass, 23)
    state = hass.states.get(CLIMATE)
    assert state and state.state == "heat"
    assert state.attributes["temperature"] == 22
    assert state.attributes["current_temperature"] == 21.4
    assert state.attributes["hvac_modes"] == ["heat", "off"]
    assert state.attributes["preset_mode"] == "low"
    assert state.attributes["preset_modes"] == ["none", "low", "medium", "high"]
    battery = "sensor.smart_gulvvarme_kitchen_battery"
    assert hass.states.is_state(battery, "91")

    write_api.patch(
        ROOM_URL,
        payload={
            "id": "room-a",
            "target_temperature": 24,
            "sensor": None,
            "current_temperature": None,
        },
    )
    await set_target(hass, 24)
    assert hass.states.is_state(battery, "unknown")
    state = hass.states.get(CLIMATE)
    assert state and state.attributes["current_temperature"] is None

    write_api.patch(ROOM_URL, payload={"id": "room-a"})
    with pytest.raises(HomeAssistantError):
        await set_target(hass, 25)
    state = hass.states.get(CLIMATE)
    assert state and state.attributes["temperature"] == 24
