"""Manual control through Home Assistant."""

import asyncio

import pytest
from aioresponses import CallbackResult, aioresponses
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from yarl import URL

from .helpers import CLIMATE, ROOMS, advance
from .test_climate import CONTROLLED, ROOM_URL, controlled, set_target  # noqa: F401

pytestmark = pytest.mark.usefixtures("controlled")
NUMBER = "number.kitchen_manual_duty_cycle"


async def select(hass: HomeAssistant, value: float) -> None:
    await hass.services.async_call(
        "number", "set_value", {"entity_id": NUMBER, "value": value}, blocking=True
    )


async def test_prepare_percentage(hass: HomeAssistant, write_api: aioresponses) -> None:
    state = hass.states.get(NUMBER)
    assert state and float(state.state) == 0
    assert state.attributes["mode"] == "auto"
    assert state.attributes["step"] == 1
    write_api.patch(
        ROOM_URL,
        payload={**CONTROLLED, "manual_power": {"enabled": False, "power": 0.32}},
    )
    await select(hass, 30)
    [request] = write_api.requests["PATCH", URL(ROOM_URL)]
    assert request.kwargs["json"] == {"manual_power": {"enabled": False, "power": 0.3}}
    state = hass.states.get(NUMBER)
    assert state and float(state.state) == 32


SWITCH = "switch.kitchen_manual_override"


async def toggle(hass: HomeAssistant, service: str) -> None:
    await hass.services.async_call(
        "switch", service, {"entity_id": SWITCH}, blocking=True
    )


@pytest.mark.parametrize("selection", [None, 0, 0.004, 0.416, 0.41, 1])
async def test_override(
    hass: HomeAssistant, write_api: aioresponses, selection: float | None
) -> None:
    write_api.get(
        ROOMS,
        payload=[
            {
                **CONTROLLED,
                "power": 0.8,
                "manual_power": {"enabled": False, "power": selection},
            }
        ],
    )
    await advance(hass, 62)
    percentage = round((selection or 0) * 100)
    assert hass.states.is_state(NUMBER, str(percentage))
    for service, enabled in (("turn_on", True), ("turn_off", False)):
        manual = {"enabled": enabled, "power": percentage / 100}
        stopped = enabled and not percentage
        reply = {**CONTROLLED, "manual_power": manual}
        if stopped:
            reply.update(hvac_mode="off", hvac_action="off", power=0)
        write_api.patch(ROOM_URL, payload=reply)
        await toggle(hass, service)
        request = write_api.requests["PATCH", URL(ROOM_URL)][-1]
        assert request.kwargs["json"] == {"manual_power": manual}
        assert hass.states.is_state(SWITCH, "on" if enabled else "off")
        assert hass.states.is_state(NUMBER, str(percentage))
        state = hass.states.get(CLIMATE)
        assert state and state.state == ("off" if stopped else "heat")
        assert state.attributes["hvac_action"] == ("off" if stopped else "heating")


@pytest.mark.parametrize("value", [-1, 0.5, 101])
async def test_invalid_percentage(
    hass: HomeAssistant, write_api: aioresponses, value: float
) -> None:
    with pytest.raises(HomeAssistantError):
        await select(hass, value)
    assert ("PATCH", URL(ROOM_URL)) not in write_api.requests


@pytest.mark.parametrize(
    "reply",
    [
        {"status": 403},
        {"payload": {**CONTROLLED, "manual_power": {}}},
        {"payload": {**CONTROLLED, "manual_power": {"enabled": True, "power": 2}}},
    ],
)
async def test_rejected_override(
    hass: HomeAssistant, write_api: aioresponses, reply: dict
) -> None:
    write_api.patch(ROOM_URL, **reply)
    with pytest.raises(HomeAssistantError):
        await toggle(hass, "turn_on")
    assert hass.states.is_state(SWITCH, "off")


async def test_queued_switch_uses_confirmed_selection(
    hass: HomeAssistant, write_api: aioresponses
) -> None:
    started = asyncio.Event()
    release = asyncio.Event()

    async def delayed(*args: object, **kwargs: object) -> CallbackResult:
        started.set()
        await release.wait()
        return CallbackResult(
            payload={**CONTROLLED, "manual_power": {"enabled": False, "power": 0.65}}
        )

    write_api.patch(ROOM_URL, callback=delayed)
    write_api.patch(
        ROOM_URL,
        payload={**CONTROLLED, "manual_power": {"enabled": True, "power": 0.65}},
    )
    first = asyncio.create_task(select(hass, 60))
    await asyncio.wait_for(started.wait(), 2)
    second = asyncio.create_task(toggle(hass, "turn_on"))
    await asyncio.sleep(0)
    release.set()
    await asyncio.gather(first, second)
    _, request = write_api.requests["PATCH", URL(ROOM_URL)]
    assert request.kwargs["json"] == {"manual_power": {"enabled": True, "power": 0.65}}


async def test_thermostat_stops_manual_heating(
    hass: HomeAssistant, write_api: aioresponses
) -> None:
    write_api.get(
        ROOMS, payload=[{**CONTROLLED, "manual_power": {"enabled": True, "power": 0.4}}]
    )
    await advance(hass, 62)
    for service, mode, switch in (
        ("turn_off", "off", "on"),
        ("turn_on", "heat", "off"),
    ):
        write_api.patch(ROOM_URL, payload={"id": "room-a", "hvac_mode": mode})
        await hass.services.async_call(
            "climate", service, {"entity_id": CLIMATE}, blocking=True
        )
        assert hass.states.is_state(CLIMATE, mode)
        assert hass.states.is_state(SWITCH, switch)
        assert hass.states.is_state(NUMBER, "0")


async def test_manual_changes_update_thermostat(
    hass: HomeAssistant, write_api: aioresponses
) -> None:
    write_api.patch(
        ROOM_URL,
        payload={"id": "room-a", "manual_power": {"enabled": True, "power": 0}},
    )
    await toggle(hass, "turn_on")
    assert hass.states.is_state(CLIMATE, "off")
    assert hass.states.is_state(SWITCH, "on")
    state = hass.states.get(CLIMATE)
    assert state and state.attributes.get("hvac_action") is None

    write_api.patch(
        ROOM_URL,
        payload={
            "id": "room-a",
            "manual_power": {"enabled": True, "power": 0.32},
            "hvac_action": "idle",
            "power": 0,
        },
    )
    await select(hass, 30)
    state = hass.states.get(CLIMATE)
    assert state and state.state == "heat"
    assert state.attributes["hvac_action"] == "idle"
    assert hass.states.is_state(SWITCH, "on")
    assert hass.states.is_state(NUMBER, "32")
    assert [r.kwargs["json"] for r in write_api.requests["PATCH", URL(ROOM_URL)]] == [
        {"manual_power": {"enabled": True, "power": 0}},
        {"manual_power": {"enabled": True, "power": 0.3}},
    ]


async def test_app_changes_across_outage_and_reload(
    hass: HomeAssistant, write_api: aioresponses
) -> None:
    automatic = {
        **CONTROLLED,
        "power": 0,
        "hvac_action": "idle",
        "manual_power": {"enabled": False, "power": 0.29},
    }
    write_api.get(ROOMS, payload=[automatic])
    await advance(hass, 62)
    state = hass.states.get(CLIMATE)
    assert state and state.state == "heat" and state.attributes["hvac_action"] == "idle"
    assert hass.states.is_state(SWITCH, "off")
    assert hass.states.is_state(NUMBER, "29")

    write_api.patch(ROOM_URL, status=503)
    with pytest.raises(HomeAssistantError):
        await toggle(hass, "turn_on")
    write_api.get(ROOMS, status=503)
    await advance(hass, 124)
    for entity_id in (CLIMATE, SWITCH, NUMBER):
        assert hass.states.is_state(entity_id, "unavailable")

    stopped = {
        **automatic,
        "hvac_action": "off",
        "manual_power": {"enabled": True, "power": 0},
    }
    del stopped["hvac_mode"]
    write_api.get(ROOMS, payload=[stopped])
    await advance(hass, 186)
    assert hass.states.is_state(CLIMATE, "off")
    assert hass.states.is_state(SWITCH, "on")
    assert hass.states.is_state(NUMBER, "0")

    write_api.get(ROOMS, payload=[automatic])
    [entry] = hass.config_entries.async_entries("smart_gulvvarme")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.is_state(CLIMATE, "heat")
    assert hass.states.is_state(SWITCH, "off")
    assert hass.states.is_state(NUMBER, "29")
    assert len(write_api.requests["PATCH", URL(ROOM_URL)]) == 1


async def test_app_resumed_heating_during_target_change(
    hass: HomeAssistant, write_api: aioresponses
) -> None:
    write_api.get(
        ROOMS, payload=[{**CONTROLLED, "hvac_mode": "off", "hvac_action": "off"}]
    )
    await advance(hass, 62)
    assert hass.states.is_state(SWITCH, "on")
    write_api.patch(
        ROOM_URL,
        payload={"id": "room-a", "target_temperature": 22, "hvac_mode": "heat"},
    )
    await set_target(hass, 22)
    assert hass.states.is_state(CLIMATE, "heat")
    assert hass.states.is_state(SWITCH, "off")


@pytest.mark.parametrize(
    "partial, expected", [({"enabled": True}, "40"), ({"power": 0.3}, "30")]
)
async def test_partial_override_during_target_change(
    hass: HomeAssistant, write_api: aioresponses, partial: dict, expected: str
) -> None:
    write_api.get(
        ROOMS, payload=[{**CONTROLLED, "manual_power": {"enabled": True, "power": 0.4}}]
    )
    await advance(hass, 62)
    write_api.patch(
        ROOM_URL,
        payload={"id": "room-a", "target_temperature": 22, "manual_power": partial},
    )
    await set_target(hass, 22)
    assert hass.states.is_state(CLIMATE, "heat")
    assert hass.states.is_state(SWITCH, "on")
    assert hass.states.is_state(NUMBER, expected)


@pytest.mark.parametrize(
    "mode, manual",
    [
        ("heat", {"enabled": True, "power": 0}),
        (None, {"enabled": True, "power": 0}),
        ("off", {"enabled": False, "power": 0.4}),
    ],
)
async def test_conflicting_stop_confirmation(
    hass: HomeAssistant, write_api: aioresponses, mode: str | None, manual: dict
) -> None:
    write_api.patch(
        ROOM_URL, payload={**CONTROLLED, "hvac_mode": mode, "manual_power": manual}
    )
    await toggle(hass, "turn_on")
    state = hass.states.get(CLIMATE)
    assert state and state.state == "off"
    assert state.attributes.get("hvac_action") is None
    assert hass.states.is_state(SWITCH, "on")
    assert hass.states.is_state(NUMBER, "0")


async def test_active_fraction_is_distinct_from_off(
    hass: HomeAssistant, write_api: aioresponses
) -> None:
    write_api.get(
        ROOMS,
        payload=[{**CONTROLLED, "manual_power": {"enabled": True, "power": 0.004}}],
    )
    await advance(hass, 62)
    assert hass.states.is_state(NUMBER, "1")
    assert hass.states.is_state(SWITCH, "on")
    state = hass.states.get(CLIMATE)
    assert state and state.state == "heat"
    assert state.attributes["hvac_action"] == "heating"
