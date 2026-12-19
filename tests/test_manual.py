"""Manual control through Home Assistant."""

import asyncio

import pytest
from aioresponses import CallbackResult, aioresponses
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from yarl import URL

from .helpers import ROOMS, advance
from .test_climate import CONTROLLED, ROOM_URL, controlled  # noqa: F401

pytestmark = pytest.mark.usefixtures("controlled")
NUMBER = "number.smart_gulvvarme_kitchen_manual_duty_cycle"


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


SWITCH = "switch.smart_gulvvarme_kitchen_manual_override"


async def toggle(hass: HomeAssistant, service: str) -> None:
    await hass.services.async_call(
        "switch", service, {"entity_id": SWITCH}, blocking=True
    )


@pytest.mark.parametrize("selection", [None, 0, 0.41, 1])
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
    for service, enabled in (("turn_on", True), ("turn_off", False)):
        manual = {"enabled": enabled, "power": selection or 0}
        write_api.patch(ROOM_URL, payload={**CONTROLLED, "manual_power": manual})
        await toggle(hass, service)
        request = write_api.requests["PATCH", URL(ROOM_URL)][-1]
        assert request.kwargs["json"] == {"manual_power": manual}
        assert hass.states.is_state(SWITCH, "on" if enabled else "off")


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
