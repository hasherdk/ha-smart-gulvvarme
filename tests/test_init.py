"""Integration lifecycle."""

from types import MappingProxyType

from aioresponses import aioresponses
from homeassistant.config_entries import SOURCE_USER, ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant

from .helpers import KEY, KITCHEN, ROOMS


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
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
