"""Optional room diagnostics through Home Assistant."""

from aioresponses import aioresponses
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from yarl import URL

from .helpers import BUILDING, BUILDINGS, HOME, KEY, KITCHEN, ROOMS, advance


async def test_room_diagnostics(hass: HomeAssistant, api: aioresponses) -> None:
    api.get(BUILDINGS, payload=[HOME])
    api.get(BUILDING, payload=HOME, repeat=True)
    api.get(ROOMS, payload=[KITCHEN], repeat=2)
    result = await hass.config_entries.flow.async_init(
        "smart_gulvvarme", context={"source": SOURCE_USER}, data={"api_key": KEY}
    )
    await hass.async_block_till_done()
    entry = result["result"]
    registry = er.async_get(hass)
    signal = "sensor.smart_gulvvarme_kitchen_signal_strength"
    measured = "sensor.smart_gulvvarme_kitchen_last_measurement"
    for entity_id in (signal, measured):
        entity = registry.async_get(entity_id)
        assert entity and entity.disabled_by is er.RegistryEntryDisabler.INTEGRATION
        assert entity.entity_category is EntityCategory.DIAGNOSTIC
        assert hass.states.get(entity_id) is None
        registry.async_update_entity(entity_id, disabled_by=None)

    assert await hass.config_entries.async_reload(entry.entry_id)
    for entity_id in (signal, measured):
        state = hass.states.get(entity_id)
        assert state and state.state == "unknown"

    sensor = {"id": "a", "rssi": -71, "timestamp": "2026-09-03T13:40:00+02:00"}
    api.get(ROOMS, payload=[{**KITCHEN, "sensor": sensor}])
    await advance(hass, 62)
    assert len(api.requests["GET", URL(ROOMS)]) == 3
    strength = hass.states.get(signal)
    assert strength and strength.state == "-71"
    assert strength.attributes["unit_of_measurement"] == "dBm"
    timestamp = hass.states.get(measured)
    assert timestamp and timestamp.state == "2026-09-03T11:40:00+00:00"
    assert timestamp.attributes["device_class"] == "timestamp"
