"""Gateway status through Home Assistant."""

from aioresponses import aioresponses
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant

from .helpers import BUILDING, BUILDINGS, HOME, KEY, KITCHEN, ROOMS, TEMP, advance

CONNECTED = "binary_sensor.smart_gulvvarme_home_gateway"
CONTACT = "sensor.smart_gulvvarme_home_last_gateway_contact"


async def test_gateway_outage(hass: HomeAssistant, api: aioresponses) -> None:
    api.get(BUILDINGS, payload=[HOME])
    api.get(BUILDING, payload=HOME)
    api.get(ROOMS, payload=[KITCHEN])
    await hass.config_entries.flow.async_init(
        "smart_gulvvarme", context={"source": SOURCE_USER}, data={"api_key": KEY}
    )
    await hass.async_block_till_done()
    assert hass.states.is_state(CONNECTED, "on")
    assert hass.states.is_state(CONTACT, "2026-09-03T11:42:00+00:00")
    assert hass.states.is_state(TEMP, "21.4")

    api.get(
        BUILDING,
        payload={**HOME, "available": False, "last_seen": "2026-09-03T11:43:00Z"},
    )
    api.get(ROOMS, payload=[KITCHEN])
    await advance(hass, 62)
    assert hass.states.is_state(CONNECTED, "off")
    assert hass.states.is_state(CONTACT, "2026-09-03T11:43:00+00:00")
    assert hass.states.is_state(TEMP, "unavailable")

    api.get(BUILDING, payload={**HOME, "available": False})
    api.get(ROOMS, status=500)
    await advance(hass, 125)
    assert hass.states.is_state(CONNECTED, "off")
    assert hass.states.is_state(CONTACT, "2026-09-03T11:42:00+00:00")
    assert hass.states.is_state(TEMP, "unavailable")

    api.get(BUILDING, status=500)
    api.get(ROOMS, payload=[KITCHEN])
    await advance(hass, 190)
    for entity in (CONNECTED, CONTACT, TEMP):
        assert hass.states.is_state(entity, "unavailable")

    api.get(BUILDING, payload=HOME)
    api.get(ROOMS, payload=[{**KITCHEN, "current_temperature": 22.7, "power": 0}])
    await advance(hass, 255)
    assert hass.states.is_state(CONNECTED, "on")
    assert hass.states.is_state(TEMP, "22.7")
    assert hass.states.is_state("sensor.kitchen_valve_duty_cycle", "0")


async def test_never_connected(hass: HomeAssistant, api: aioresponses) -> None:
    new = {**HOME, "available": None, "last_seen": None}
    api.get(BUILDINGS, payload=[new, {"id": "house-b"}])
    api.get(BUILDING, payload=new)
    api.get(ROOMS, payload=[KITCHEN])
    flow = hass.config_entries.flow
    result = await flow.async_init(
        "smart_gulvvarme",
        context={"source": SOURCE_USER},
        data={"api_key": KEY, "enable_control": False},
    )
    result = await flow.async_configure(result["flow_id"], {"building_id": HOME["id"]})
    assert result["step_id"] == "never_connected"
    result = await flow.async_configure(result["flow_id"], {})
    assert result["result"].options == {"enable_control": False}
    await hass.async_block_till_done()
    for entity in (CONNECTED, CONTACT):
        assert hass.states.is_state(entity, "unknown")
    assert hass.states.is_state(TEMP, "unavailable")
