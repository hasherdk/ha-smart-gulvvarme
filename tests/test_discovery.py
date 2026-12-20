"""Room discovery and registry continuity."""

import pytest
from aioresponses import aioresponses
from homeassistant.config_entries import SOURCE_USER, ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.smart_gulvvarme import async_remove_config_entry_device

from .helpers import BUILDING, BUILDINGS, HOME, KEY, KITCHEN, ROOMS, advance

OFFICE = {"id": "room-b", "name": "Office", "current_temperature": 19.5}


@pytest.fixture
async def entry(hass: HomeAssistant, api: aioresponses) -> ConfigEntry:
    api.get(BUILDINGS, payload=[HOME])
    api.get(BUILDING, payload=HOME, repeat=True)
    api.get(ROOMS, payload=[KITCHEN])
    result = await hass.config_entries.flow.async_init(
        "smart_gulvvarme", context={"source": SOURCE_USER}, data={"api_key": KEY}
    )
    await hass.async_block_till_done()
    return result["result"]


async def test_room_discovery(
    hass: HomeAssistant, api: aioresponses, entry: ConfigEntry
) -> None:
    entry_id = entry.entry_id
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
    assert device and device.name == "Dining"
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
    hass: HomeAssistant, api: aioresponses, entry: ConfigEntry
) -> None:
    assert entry.supports_remove_device
    device = next(
        device
        for device in dr.async_entries_for_config_entry(
            dr.async_get(hass), entry.entry_id
        )
        if device.name == "Kitchen"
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
    for domain in ("climate", "switch", "number"):
        assert hass.states.async_entity_ids(domain)
    assert any(
        hass.states.is_state(entity.entity_id, "21.4")
        for entity in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
    )


@pytest.mark.parametrize(
    ("language", "room", "sensor", "thermostat", "switch", "number"),
    [
        (
            "en",
            "Office",
            "sensor.office_temperature",
            "climate.office",
            "switch.office_manual_override",
            "number.office_manual_duty_cycle",
        ),
        (
            "da",
            "Kontor",
            "sensor.kontor_temperatur",
            "climate.kontor",
            "switch.kontor_manuel_overstyring",
            "number.kontor_manuel_abningsandel",
        ),
    ],
)
async def test_room_names_on_discovery_and_upgrade(
    hass: HomeAssistant,
    api: aioresponses,
    language: str,
    room: str,
    sensor: str,
    thermostat: str,
    switch: str,
    number: str,
) -> None:
    hass.config.language = language
    api.get(BUILDINGS, payload=[HOME])
    api.get(BUILDING, payload=HOME, repeat=True)
    rooms = [{**OFFICE, "name": room}, {**KITCHEN, "name": room}]
    api.get(ROOMS, payload=rooms, repeat=True)
    result = await hass.config_entries.flow.async_init(
        "smart_gulvvarme", context={"source": SOURCE_USER}, data={"api_key": KEY}
    )
    entry = result["result"]
    await hass.async_block_till_done()
    hass.config_entries.async_update_entry(entry, options={"enable_control": True})
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    registry = er.async_get(hass)
    temperature = registry.async_get(sensor)
    climate = registry.async_get(thermostat)
    assert temperature and climate and temperature.device_id
    assert temperature.device_id == climate.device_id
    for entity_id in (sensor, thermostat, switch, number):
        entity = registry.async_get(entity_id)
        assert entity and entity.device_id == temperature.device_id
        assert hass.states.get(entity_id)
        assert hass.states.get(f"{entity_id}_2")

    # Recreate registry values saved by 0.2.0 and a user-customized sensor.
    devices = dr.async_get(hass)
    area = ar.async_get(hass).async_create("Upstairs")
    devices.async_update_device(
        temperature.device_id,
        name=f"Smart Gulvvarme {room}",
        name_by_user="Study",
        area_id=area.id,
    )
    legacy = f"climate.smart_gulvvarme_{room.lower()}"
    registry.async_update_entity(thermostat, new_entity_id=legacy)
    registry.async_update_entity(sensor, new_entity_id="sensor.desk", name="Desk")
    await hass.async_block_till_done()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    device = devices.async_get(temperature.device_id)
    assert device and device.name == room
    assert device.name_by_user == "Study"
    assert device.area_id == area.id
    for entity_id, original in ((legacy, climate), ("sensor.desk", temperature)):
        restored = registry.async_get(entity_id)
        assert restored and restored.unique_id == original.unique_id
        assert restored.device_id == device.id
        assert hass.states.get(entity_id)
    desk = registry.async_get("sensor.desk")
    assert desk and desk.name == "Desk"
