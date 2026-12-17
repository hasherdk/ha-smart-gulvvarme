"""Heating mode actions through Home Assistant."""

import pytest
from aioresponses import aioresponses
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from yarl import URL

from .helpers import ROOMS, advance
from .test_climate import (
    CLIMATE,
    CONTROLLED,
    ROOM_URL,
    controlled,  # noqa: F401
    set_target,
)

pytestmark = pytest.mark.usefixtures("controlled")


async def test_pause_and_resume(hass: HomeAssistant, write_api: aioresponses) -> None:
    stopped = {**CONTROLLED, "hvac_mode": "off", "hvac_action": "off", "power": 0}
    write_api.patch(ROOM_URL, payload=stopped)
    await hass.services.async_call(
        "climate",
        "set_hvac_mode",
        {"entity_id": CLIMATE, "hvac_mode": "off"},
        blocking=True,
    )
    state = hass.states.get(CLIMATE)
    assert state and state.state == "off"
    assert state.attributes["preset_mode"] == "low"
    assert state.attributes["temperature"] == 21.5
    assert state.attributes["hvac_action"] == "off"

    write_api.patch(ROOM_URL, payload={**stopped, "target_temperature": 23})
    await set_target(hass, 23)
    state = hass.states.get(CLIMATE)
    assert state and state.state == "off"
    assert state.attributes["preset_mode"] == "low"
    assert state.attributes["temperature"] == 23

    write_api.patch(
        ROOM_URL,
        payload={
            **CONTROLLED,
            "hvac_action": "idle",
            "power": 0,
            "target_temperature": 23,
        },
    )
    await hass.services.async_call(
        "climate",
        "set_hvac_mode",
        {"entity_id": CLIMATE, "hvac_mode": "heat"},
        blocking=True,
    )
    state = hass.states.get(CLIMATE)
    assert state and state.state == "heat"
    assert state.attributes["hvac_action"] == "idle"
    assert state.attributes["preset_mode"] == "low"
    assert state.attributes["temperature"] == 23
    assert [r.kwargs["json"] for r in write_api.requests["PATCH", URL(ROOM_URL)]] == [
        {"hvac_mode": "off"},
        {"target_temperature": 23},
        {"hvac_mode": "heat"},
    ]


async def test_turn_off_and_on(hass: HomeAssistant, write_api: aioresponses) -> None:
    write_api.patch(ROOM_URL, payload={**CONTROLLED, "hvac_mode": "off"})
    write_api.patch(ROOM_URL, payload=CONTROLLED)
    for service in ("turn_off", "turn_on"):
        await hass.services.async_call(
            "climate", service, {"entity_id": CLIMATE}, blocking=True
        )
    assert [r.kwargs["json"] for r in write_api.requests["PATCH", URL(ROOM_URL)]] == [
        {"hvac_mode": "off"},
        {"hvac_mode": "heat"},
    ]


async def test_only_advertised_modes(
    hass: HomeAssistant, write_api: aioresponses
) -> None:
    write_api.get(ROOMS, payload=[{**CONTROLLED, "hvac_modes": ["heat"]}])
    await advance(hass, 62)
    state = hass.states.get(CLIMATE)
    assert state and state.attributes["hvac_modes"] == ["heat"]
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "climate",
            "set_hvac_mode",
            {"entity_id": CLIMATE, "hvac_mode": "off"},
            blocking=True,
        )
    assert ("PATCH", URL(ROOM_URL)) not in write_api.requests


async def test_explicit_mode_with_target(
    hass: HomeAssistant, write_api: aioresponses
) -> None:
    write_api.patch(
        ROOM_URL, payload={**CONTROLLED, "target_temperature": 19, "hvac_mode": "off"}
    )
    await hass.services.async_call(
        "climate",
        "set_temperature",
        {"entity_id": CLIMATE, "temperature": 19, "hvac_mode": "off"},
        blocking=True,
    )
    [request] = write_api.requests["PATCH", URL(ROOM_URL)]
    assert request.kwargs["json"] == {"target_temperature": 19, "hvac_mode": "off"}


async def test_combined_action_rejects_unavailable_mode(
    hass: HomeAssistant, write_api: aioresponses
) -> None:
    write_api.get(ROOMS, payload=[{**CONTROLLED, "hvac_modes": ["heat"]}])
    await advance(hass, 62)
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "climate",
            "set_temperature",
            {"entity_id": CLIMATE, "temperature": 19, "hvac_mode": "off"},
            blocking=True,
        )
    assert ("PATCH", URL(ROOM_URL)) not in write_api.requests
