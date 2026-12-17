"""Room discovery and registry continuity."""

from aioresponses import aioresponses
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.smart_gulvvarme import async_remove_config_entry_device

from .helpers import BUILDING, BUILDINGS, HOME, KEY, KITCHEN, ROOMS, advance

OFFICE = {"id": "room-b", "name": "Office", "current_temperature": 19.5}


async def test_room_discovery(hass: HomeAssistant, api: aioresponses) -> None:
    api.get(BUILDINGS, payload=[HOME])
    api.get(BUILDING, payload=HOME, repeat=True)
    api.get(ROOMS, payload=[KITCHEN])
    result = await hass.config_entries.flow.async_init(
        "smart_gulvvarme", context={"source": SOURCE_USER}, data={"api_key": KEY}
    )
    await hass.async_block_till_done()
    entry_id = result["result"].entry_id
    registry = er.async_get(hass)

    def temperatures() -> list[str]:
        return [
            entity.entity_id
            for entity in er.async_entries_for_config_entry(registry, entry_id)
            if entity.original_device_class == "temperature"
        ]

    (kitchen,) = temperatures()
    api.get(ROOMS, payload=[OFFICE])
    await advance(hass, 62)
    assert hass.states.is_state(kitchen, "unavailable")
    assert len(temperatures()) == 2
    (office,) = set(temperatures()) - {kitchen}
    assert hass.states.is_state(office, "19.5")

    devices = dr.async_get(hass)
    kitchen_entry = registry.async_get(kitchen)
    assert kitchen_entry and kitchen_entry.device_id
    device_id = kitchen_entry.device_id
    devices.async_update_device(device_id, name_by_user="My kitchen")
    registry.async_update_entity(kitchen, name="Breakfast temperature")

    renamed = {**KITCHEN, "name": "Dining"}
    api.get(ROOMS, payload=[renamed, OFFICE])
    await advance(hass, 125)
    assert set(temperatures()) == {kitchen, office}
    assert hass.states.is_state(kitchen, "21.4")
    device = devices.async_get(device_id)
    assert device and device.name == "Smart Gulvvarme Dining"
    assert device.name_by_user == "My kitchen"
    state = hass.states.get(kitchen)
    assert (
        state
        and state.attributes["friendly_name"] == "My kitchen Breakfast temperature"
    )

    api.get(ROOMS, payload=[OFFICE])
    assert await hass.config_entries.async_reload(entry_id)
    await hass.async_block_till_done()
    assert hass.states.is_state(kitchen, "unavailable")
    assert hass.states.is_state(office, "19.5")

    api.get(ROOMS, payload=[{**renamed, "current_temperature": 23.5}, OFFICE])
    await advance(hass, 62)
    assert set(temperatures()) == {kitchen, office}
    assert hass.states.is_state(kitchen, "23.5")
    restored = registry.async_get(kitchen)
    assert restored and restored.device_id == device_id
    assert restored.name == "Breakfast temperature"


async def test_user_can_remove_missing_room(
    hass: HomeAssistant, api: aioresponses
) -> None:
    api.get(BUILDINGS, payload=[HOME])
    api.get(BUILDING, payload=HOME, repeat=True)
    api.get(ROOMS, payload=[KITCHEN])
    result = await hass.config_entries.flow.async_init(
        "smart_gulvvarme", context={"source": SOURCE_USER}, data={"api_key": KEY}
    )
    await hass.async_block_till_done()
    entry = result["result"]
    assert entry.supports_remove_device
    device = next(
        device
        for device in dr.async_entries_for_config_entry(
            dr.async_get(hass), entry.entry_id
        )
        if device.name == "Smart Gulvvarme Kitchen"
    )

    assert not await async_remove_config_entry_device(hass, entry, device)
    api.get(ROOMS, status=500)
    await advance(hass, 62)
    assert not await async_remove_config_entry_device(hass, entry, device)

    api.get(ROOMS, payload=[])
    await advance(hass, 125)
    assert await async_remove_config_entry_device(hass, entry, device)
    dr.async_get(hass).async_remove_device(device.id)
    await hass.async_block_till_done()
    api.get(ROOMS, payload=[KITCHEN])
    await advance(hass, 190)
    assert any(
        hass.states.is_state(entity.entity_id, "21.4")
        for entity in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
    )
