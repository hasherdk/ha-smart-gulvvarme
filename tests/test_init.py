"""Integration lifecycle."""

from types import MappingProxyType

from aioresponses import aioresponses
from homeassistant.config_entries import SOURCE_USER, ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from yarl import URL

from .helpers import KEY, KITCHEN, ROOMS, advance


async def test_load_and_unload(hass: HomeAssistant, api: aioresponses) -> None:
    entry = ConfigEntry(
        domain="smart_gulvvarme",
        title="Home",
        unique_id="house-a",
        data={"api_key": KEY, "building_id": "house-a"},
        version=1,
        minor_version=1,
        source=SOURCE_USER,
        options={},
        discovery_keys=MappingProxyType({}),
        subentries_data=None,
    )
    api.get(ROOMS, payload=[KITCHEN, {"id": "room-b", "name": "Hall"}])
    await hass.config_entries.async_add(entry)
    assert entry.state is ConfigEntryState.LOADED
    kitchen = hass.states.get("sensor.smart_gulvvarme_kitchen_temperature")
    assert kitchen and kitchen.state == "21.4"
    assert kitchen.attributes["unit_of_measurement"] == "°C"
    hall = hass.states.get("sensor.smart_gulvvarme_hall_temperature")
    assert hall and hall.state == "unknown"

    devices = dr.async_get(hass)
    kitchen_device = devices.async_get_device_by_identifier(
        ("smart_gulvvarme", "house-a:room-a"), entry.entry_id
    )
    assert kitchen_device and kitchen_device.name == "Smart Gulvvarme Kitchen"
    hall_device = devices.async_get_device_by_identifier(
        ("smart_gulvvarme", "house-a:room-b"), entry.entry_id
    )
    assert hall_device and hall_device.id != kitchen_device.id

    calls = api.requests["GET", URL(ROOMS)]
    api.get(
        ROOMS,
        payload=[
            {**KITCHEN, "current_temperature": 22.5},
            {"id": "room-b", "name": "Hall"},
        ],
    )
    await advance(hass, 58)
    assert len(calls) == 1
    await advance(hass, 62)
    assert len(calls) == 2
    kitchen = hass.states.get("sensor.smart_gulvvarme_kitchen_temperature")
    assert kitchen and kitchen.state == "22.5"
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    await advance(hass, 130)
    assert len(calls) == 2
    api.get(ROOMS, payload=[KITCHEN])
    assert await hass.config_entries.async_setup(entry.entry_id)
    kitchen = hass.states.get("sensor.smart_gulvvarme_kitchen_temperature")
    assert kitchen and kitchen.state == "21.4"
    assert len(calls) == 3
