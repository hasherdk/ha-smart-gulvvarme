"""Independent building setup and monitoring."""

from aioresponses import aioresponses
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry

from .helpers import BUILDING, BUILDINGS, HOME, KEY, KITCHEN, ROOMS, advance


async def test_only_building(hass: HomeAssistant, api: aioresponses) -> None:
    api.get(BUILDINGS, payload=[HOME])
    api.get(BUILDING, payload=HOME)
    api.get(ROOMS, payload=[KITCHEN])
    result = await hass.config_entries.flow.async_init(
        "smart_gulvvarme", context={"source": SOURCE_USER}, data={"api_key": KEY}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == "house-a"
    await hass.async_block_till_done()

    api.get(BUILDINGS, payload=[HOME])
    duplicate = await hass.config_entries.flow.async_init(
        "smart_gulvvarme",
        context={"source": SOURCE_USER},
        data={"api_key": "other-key"},
    )
    assert duplicate["type"] is FlowResultType.ABORT
    assert duplicate["reason"] == "already_configured"
    assert hass.config_entries.async_entries("smart_gulvvarme") == [result["result"]]
    assert result["result"].data["api_key"] == KEY


async def test_independent_kitchens(hass: HomeAssistant, api: aioresponses) -> None:
    holiday = {**HOME, "id": "house-b", "name": "Holiday home"}
    holiday_url = f"{BUILDINGS}/house-b"
    api.get(BUILDINGS, payload=[HOME, holiday], repeat=True)
    api.get(BUILDING, payload=HOME, repeat=True)
    api.get(holiday_url, payload=holiday, repeat=True)
    api.get(ROOMS, payload=[KITCHEN])
    api.get(f"{holiday_url}/rooms", payload=[{**KITCHEN, "current_temperature": 17.5}])

    flow = hass.config_entries.flow
    entries = []
    for building_id in ("house-a", "house-b"):
        choice = await flow.async_init(
            "smart_gulvvarme", context={"source": SOURCE_USER}, data={"api_key": KEY}
        )
        assert choice["step_id"] == "building"
        result = await flow.async_configure(
            choice["flow_id"], {"building_id": building_id}
        )
        assert result["type"] is FlowResultType.CREATE_ENTRY
        entries.append(result["result"])
        await hass.async_block_till_done()

    registry = entity_registry.async_get(hass)
    home, away = [
        next(
            entity
            for entity in entity_registry.async_entries_for_config_entry(
                registry, entry.entry_id
            )
            if entity.original_device_class == "temperature"
        )
        for entry in entries
    ]
    assert home.device_id and away.device_id and home.device_id != away.device_id
    assert hass.states.is_state(home.entity_id, "21.4")
    assert hass.states.is_state(away.entity_id, "17.5")

    api.get(ROOMS, status=500)
    api.get(f"{holiday_url}/rooms", payload=[{**KITCHEN, "current_temperature": 18.5}])
    await advance(hass, 62)
    assert hass.states.is_state(home.entity_id, "unavailable")
    assert hass.states.is_state(away.entity_id, "18.5")

    assert await hass.config_entries.async_unload(entries[0].entry_id)
    api.get(f"{holiday_url}/rooms", payload=[{**KITCHEN, "current_temperature": 19.5}])
    await advance(hass, 125)
    assert hass.states.is_state(away.entity_id, "19.5")
