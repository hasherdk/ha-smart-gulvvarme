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


def patch_payloads(write_api: aioresponses) -> list[dict]:
    return [r.kwargs["json"] for r in write_api.requests["PATCH", URL(ROOM_URL)]]


async def select(hass: HomeAssistant, value: float) -> None:
    await hass.services.async_call(
        "number", "set_value", {"entity_id": NUMBER, "value": value}, blocking=True
    )


async def automatic_room(
    hass: HomeAssistant, write_api: aioresponses, power: float | None = None
) -> None:
    write_api.get(
        ROOMS,
        payload=[{**CONTROLLED, "manual_power": {"enabled": False, "power": power}}],
    )
    await advance(hass, 62)


@pytest.mark.parametrize("percentage,fraction", [(0, 0), (15, 0.15), (100, 1)])
async def test_prepare_percentage(
    hass: HomeAssistant, write_api: aioresponses, percentage: int, fraction: float
) -> None:
    await automatic_room(hass, write_api)
    state = hass.states.get(NUMBER)
    assert state and state.state == "unknown"
    assert state.attributes["mode"] == "auto"
    assert state.attributes["step"] == 1
    prepared = {"enabled": False, "power": fraction}
    active = {"enabled": True, "power": fraction}
    adjusted = {"enabled": True, "power": 0.3}
    disabled = {"enabled": False, "power": 0.3}
    for manual in (prepared, active, adjusted, disabled):
        write_api.patch(ROOM_URL, payload={**CONTROLLED, "manual_power": manual})
    await select(hass, percentage)
    assert hass.states.is_state(NUMBER, str(percentage))
    assert hass.states.is_state(SWITCH, "off")
    await toggle(hass, "turn_on")
    assert hass.states.is_state(SWITCH, "on")
    await select(hass, 30)
    assert hass.states.is_state(SWITCH, "on")
    await toggle(hass, "turn_off")
    assert hass.states.is_state(SWITCH, "off")
    assert hass.states.is_state(NUMBER, "30")
    assert patch_payloads(write_api) == [
        {"manual_power": manual} for manual in (prepared, active, adjusted, disabled)
    ]


SWITCH = "switch.kitchen_manual_override"


async def toggle(hass: HomeAssistant, service: str) -> None:
    await hass.services.async_call(
        "switch", service, {"entity_id": SWITCH}, blocking=True
    )


@pytest.mark.parametrize(
    "selection,display",
    [(0, "0"), (0.004, "1"), (0.416, "42"), (0.41, "41"), (1, "100")],
)
async def test_override(
    hass: HomeAssistant, write_api: aioresponses, selection: float, display: str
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
    assert hass.states.is_state(NUMBER, display)
    for service, enabled in (("turn_on", True), ("turn_off", False)):
        manual = {"enabled": enabled, "power": selection}
        stopped = enabled and selection == 0
        reply = {**CONTROLLED, "manual_power": manual}
        if stopped:
            reply.update(hvac_mode="off", hvac_action="off", power=0)
        write_api.patch(ROOM_URL, payload=reply)
        await toggle(hass, service)
        request = write_api.requests["PATCH", URL(ROOM_URL)][-1]
        assert request.kwargs["json"] == {"manual_power": manual}
        assert hass.states.is_state(SWITCH, "on" if enabled else "off")
        assert hass.states.is_state(NUMBER, display)
        state = hass.states.get(CLIMATE)
        assert state and state.state == ("off" if stopped else "heat")
        assert state.attributes["hvac_action"] == ("off" if stopped else "heating")


@pytest.mark.parametrize("value", [-1, 0.5, 101])
async def test_invalid_percentage(
    hass: HomeAssistant, write_api: aioresponses, value: float
) -> None:
    await automatic_room(hass, write_api)
    with pytest.raises(HomeAssistantError):
        await select(hass, value)
    assert ("PATCH", URL(ROOM_URL)) not in write_api.requests


@pytest.mark.parametrize(
    "reply",
    [
        {"status": 403},
        {"payload": CONTROLLED},
        {"payload": {**CONTROLLED, "manual_power": []}},
        {"payload": {**CONTROLLED, "manual_power": {"enabled": 1, "power": 0.15}}},
        {"payload": {**CONTROLLED, "manual_power": {}}},
        {"payload": {**CONTROLLED, "manual_power": {"enabled": True, "power": 2}}},
    ],
)
async def test_rejected_override(
    hass: HomeAssistant, write_api: aioresponses, reply: dict
) -> None:
    await automatic_room(hass, write_api, 0.15)
    write_api.patch(ROOM_URL, **reply)
    with pytest.raises(HomeAssistantError):
        await toggle(hass, "turn_on")
    assert hass.states.is_state(SWITCH, "off")


async def test_queued_switch_uses_confirmed_selection(
    hass: HomeAssistant, write_api: aioresponses
) -> None:
    await automatic_room(hass, write_api)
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


@pytest.mark.parametrize("reported", [True, False])
async def test_thermostat_off_then_heat(
    hass: HomeAssistant, write_api: aioresponses, reported: bool
) -> None:
    await automatic_room(hass, write_api)
    for service, mode, enabled, power, switch, number in (
        ("turn_off", "off", True, 0, "on", "0"),
        ("turn_on", "heat", False, None, "off", "unknown"),
    ):
        reply: dict = {"id": "room-a", "hvac_mode": mode}
        if reported:
            reply["manual_power"] = {"enabled": enabled, "power": power}
        write_api.patch(ROOM_URL, payload=reply)
        await hass.services.async_call(
            "climate", service, {"entity_id": CLIMATE}, blocking=True
        )
        assert hass.states.is_state(CLIMATE, mode)
        assert hass.states.is_state(SWITCH, switch if reported else "unknown")
        assert hass.states.is_state(NUMBER, number if reported else "unknown")
    assert patch_payloads(write_api) == [
        {"hvac_mode": "off"},
        {"hvac_mode": "heat"},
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
    stopped["hvac_mode"] = "off"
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
        ROOMS,
        payload=[
            {
                **CONTROLLED,
                "hvac_mode": "off",
                "hvac_action": "off",
                "manual_power": {"enabled": True, "power": 0},
            }
        ],
    )
    await advance(hass, 62)
    assert hass.states.is_state(SWITCH, "on")
    write_api.patch(
        ROOM_URL,
        payload={"id": "room-a", "target_temperature": 22, "hvac_mode": "heat"},
    )
    await set_target(hass, 22)
    assert hass.states.is_state(CLIMATE, "heat")
    assert hass.states.is_state(SWITCH, "unknown")
    assert hass.states.is_state(NUMBER, "unknown")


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
    "mode,manual,climate,switch,number",
    [
        ("heat", {"enabled": True, "power": 0}, "heat", "on", "0"),
        (None, {"enabled": True, "power": 0}, "unknown", "on", "0"),
        ("off", {"enabled": False, "power": 0.4}, "off", "off", "40"),
    ],
)
async def test_conflicting_confirmation(
    hass: HomeAssistant,
    write_api: aioresponses,
    mode: str | None,
    manual: dict,
    climate: str,
    switch: str,
    number: str,
) -> None:
    await automatic_room(hass, write_api, 0)
    write_api.patch(
        ROOM_URL, payload={**CONTROLLED, "hvac_mode": mode, "manual_power": manual}
    )
    await toggle(hass, "turn_on")
    assert hass.states.is_state(CLIMATE, climate)
    assert hass.states.is_state(SWITCH, switch)
    assert hass.states.is_state(NUMBER, number)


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


@pytest.mark.parametrize(
    "fields,switch,number",
    [
        ({}, "unknown", "unknown"),
        ({"manual_power": None}, "unknown", "unknown"),
        ({"manual_power": {"enabled": False}}, "off", "unknown"),
        ({"manual_power": {"power": 0.15}}, "unknown", "15"),
        ({"manual_power": {"enabled": True, "power": None}}, "on", "unknown"),
        ({"manual_power": {"enabled": None, "power": 0}}, "unknown", "0"),
    ],
)
@pytest.mark.parametrize("mode", ["off", "heat"])
async def test_independent_readings(
    hass: HomeAssistant,
    write_api: aioresponses,
    fields: dict,
    switch: str,
    number: str,
    mode: str,
) -> None:
    write_api.get(
        ROOMS, payload=[{**CONTROLLED, "hvac_mode": mode, "power": 0.8, **fields}]
    )
    await advance(hass, 62)
    assert hass.states.is_state(CLIMATE, mode)
    assert hass.states.is_state(SWITCH, switch)
    assert hass.states.is_state(NUMBER, number)


@pytest.mark.parametrize(
    "language,enable_error,select_error",
    [
        (
            "en",
            "Select a manual duty cycle before enabling manual override.",
            "Cannot change the manual duty cycle because the manual override state is unknown.",
        ),
        (
            "da",
            "Vælg en manuel åbningsandel, før du aktiverer manuel overstyring.",
            "Du kan ikke ændre den manuelle åbningsandel, fordi status for manuel overstyring er ukendt.",
        ),
    ],
)
async def test_missing_settings_block_writes(
    hass: HomeAssistant,
    write_api: aioresponses,
    language: str,
    enable_error: str,
    select_error: str,
) -> None:
    from homeassistant.helpers.translation import async_get_translations

    errors = await async_get_translations(
        hass, language, "exceptions", {"smart_gulvvarme"}
    )
    with pytest.raises(HomeAssistantError) as enable:
        await toggle(hass, "turn_on")
    with pytest.raises(HomeAssistantError) as change:
        await select(hass, 15)
    assert ("PATCH", URL(ROOM_URL)) not in write_api.requests
    for error, expected in ((enable.value, enable_error), (change.value, select_error)):
        assert (
            errors[
                f"component.{error.translation_domain}.exceptions.{error.translation_key}.message"
            ]
            == expected
        )


async def test_disable_without_selection(
    hass: HomeAssistant, write_api: aioresponses
) -> None:
    write_api.get(ROOMS, payload=[{**CONTROLLED, "manual_power": {"enabled": True}}])
    await advance(hass, 62)
    write_api.patch(
        ROOM_URL, payload={"id": "room-a", "manual_power": {"enabled": False}}
    )
    await toggle(hass, "turn_off")
    [request] = write_api.requests["PATCH", URL(ROOM_URL)]
    assert request.kwargs["json"] == {"manual_power": {"enabled": False}}
    assert hass.states.is_state(SWITCH, "off")
    assert hass.states.is_state(NUMBER, "unknown")


@pytest.mark.parametrize("manual", [None, {"enabled": False, "power": None}])
async def test_cleared_selection_stays_unknown(
    hass: HomeAssistant, write_api: aioresponses, manual: dict | None
) -> None:
    await automatic_room(hass, write_api, 0.15)
    write_api.patch(ROOM_URL, payload={"id": "room-a", "manual_power": manual})
    await toggle(hass, "turn_off")
    assert hass.states.is_state(NUMBER, "unknown")
    write_api.patch(ROOM_URL, payload={"id": "room-a", "target_temperature": 22})
    await set_target(hass, 22)
    assert hass.states.is_state(NUMBER, "unknown")
    with pytest.raises(HomeAssistantError):
        await toggle(hass, "turn_on")
    assert len(write_api.requests["PATCH", URL(ROOM_URL)]) == 2


@pytest.mark.parametrize(
    "manual", [{"enabled": False, "power": None}, {"enabled": False}, None]
)
async def test_heat_can_clear_prepared_selection(
    hass: HomeAssistant, write_api: aioresponses, manual: dict | None
) -> None:
    await automatic_room(hass, write_api, 0.15)
    write_api.patch(
        ROOM_URL, payload={"id": "room-a", "hvac_mode": "heat", "manual_power": manual}
    )
    await hass.services.async_call(
        "climate", "turn_on", {"entity_id": CLIMATE}, blocking=True
    )
    assert hass.states.is_state(CLIMATE, "heat")
    assert hass.states.is_state(NUMBER, "unknown")
    assert hass.states.is_state(SWITCH, "unknown" if manual is None else "off")


async def test_partial_stop_does_not_confirm_thermostat_mode(
    hass: HomeAssistant, write_api: aioresponses
) -> None:
    await automatic_room(hass, write_api, 0)
    write_api.patch(
        ROOM_URL,
        payload={"id": "room-a", "manual_power": {"enabled": True, "power": 0}},
    )
    await toggle(hass, "turn_on")
    assert hass.states.is_state(SWITCH, "on")
    assert hass.states.is_state(NUMBER, "0")
    assert hass.states.is_state(CLIMATE, "unknown")


@pytest.mark.parametrize(
    "reply,switch", [({"power": None}, "unknown"), ({"enabled": False}, "off")]
)
async def test_partial_disable_blocks_queued_activation(
    hass: HomeAssistant, write_api: aioresponses, reply: dict, switch: str
) -> None:
    write_api.get(
        ROOMS,
        payload=[{**CONTROLLED, "manual_power": {"enabled": True, "power": 0.15}}],
    )
    await advance(hass, 62)
    started = asyncio.Event()
    release = asyncio.Event()

    async def delayed(*args: object, **kwargs: object) -> CallbackResult:
        started.set()
        await release.wait()
        return CallbackResult(payload={"id": "room-a", "manual_power": reply})

    write_api.patch(ROOM_URL, callback=delayed)
    disable = asyncio.create_task(toggle(hass, "turn_off"))
    await asyncio.wait_for(started.wait(), 2)
    activate = asyncio.create_task(toggle(hass, "turn_on"))
    await asyncio.sleep(0)
    release.set()
    results = await asyncio.gather(disable, activate, return_exceptions=True)
    assert results[0] is None
    assert isinstance(results[1], HomeAssistantError)
    assert hass.states.is_state(SWITCH, switch)
    assert hass.states.is_state(NUMBER, "unknown")
    assert len(write_api.requests["PATCH", URL(ROOM_URL)]) == 1


async def test_external_disable_during_target_change(
    hass: HomeAssistant, write_api: aioresponses
) -> None:
    write_api.get(
        ROOMS,
        payload=[{**CONTROLLED, "manual_power": {"enabled": True, "power": 0.15}}],
    )
    await advance(hass, 62)
    write_api.patch(
        ROOM_URL,
        payload={
            **CONTROLLED,
            "target_temperature": 22,
            "manual_power": {"enabled": False},
        },
    )
    await set_target(hass, 22)
    assert hass.states.is_state(SWITCH, "off")
    assert hass.states.is_state(NUMBER, "unknown")
    with pytest.raises(HomeAssistantError):
        await toggle(hass, "turn_on")
    assert len(write_api.requests["PATCH", URL(ROOM_URL)]) == 1


@pytest.mark.parametrize(
    "reply,number", [({"enabled": False}, "unknown"), ({"power": 0.3}, "30")]
)
async def test_partial_percentage_confirmation(
    hass: HomeAssistant, write_api: aioresponses, reply: dict, number: str
) -> None:
    await automatic_room(hass, write_api, 0.15)
    write_api.patch(ROOM_URL, payload={"id": "room-a", "manual_power": reply})
    await select(hass, 30)
    assert hass.states.is_state(SWITCH, "off")
    assert hass.states.is_state(NUMBER, number)
