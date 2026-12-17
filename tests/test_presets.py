"""Comfort levels through the thermostat."""

import pytest
from aioresponses import aioresponses
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from yarl import URL

from .helpers import ROOMS, advance
from .test_climate import CLIMATE, CONTROLLED, ROOM_URL, controlled  # noqa: F401

pytestmark = pytest.mark.usefixtures("controlled")


async def test_app_changes(hass: HomeAssistant, write_api: aioresponses) -> None:
    write_api.get(ROOMS, payload=[{**CONTROLLED, "preset_modes": []}])
    await advance(hass, 62)
    state = hass.states.get(CLIMATE)
    assert state and "preset_modes" not in state.attributes
    for tick, level in enumerate(("medium", None, "none"), start=2):
        write_api.get(ROOMS, payload=[{**CONTROLLED, "preset_mode": level}])
        await advance(hass, 62 * tick)
        state = hass.states.get(CLIMATE)
        assert state and state.attributes["preset_modes"] == [
            "none",
            "low",
            "medium",
            "high",
        ]
        assert state.attributes["preset_mode"] == level


async def set_preset(hass: HomeAssistant, level: str) -> None:
    await hass.services.async_call(
        "climate",
        "set_preset_mode",
        {"entity_id": CLIMATE, "preset_mode": level},
        blocking=True,
    )


@pytest.mark.parametrize("level", ["none", "low", "medium", "high"])
async def test_set_comfort_level(
    hass: HomeAssistant, write_api: aioresponses, level: str
) -> None:
    write_api.patch(ROOM_URL, payload={**CONTROLLED, "preset_mode": level})
    await set_preset(hass, level)
    [request] = write_api.requests["PATCH", URL(ROOM_URL)]
    assert request.kwargs["json"] == {"preset_mode": level}
    state = hass.states.get(CLIMATE)
    assert state and state.state == "heat"
    assert state.attributes["temperature"] == 21.5
    assert state.attributes["preset_mode"] == level


@pytest.mark.parametrize("status", [403, 200])
async def test_unconfirmed_preset(
    hass: HomeAssistant, write_api: aioresponses, status: int
) -> None:
    write_api.patch(
        ROOM_URL, status=status, payload={**CONTROLLED, "preset_mode": None}
    )
    with pytest.raises(HomeAssistantError):
        await set_preset(hass, "medium")
    state = hass.states.get(CLIMATE)
    assert state and state.attributes["preset_mode"] == "low"
    write_api.get(ROOMS, payload=[{**CONTROLLED, "preset_modes": ["none", "low"]}])
    await advance(hass, 62)
    with pytest.raises(ServiceValidationError):
        await set_preset(hass, "high")
    assert len(write_api.requests["PATCH", URL(ROOM_URL)]) == 1


@pytest.mark.parametrize(
    "language, labels",
    [
        ("en", ["None", "Low", "Medium", "High"]),
        ("da", ["Ingen", "Lav", "Mellem", "Høj"]),
    ],
)
async def test_preset_labels(
    hass: HomeAssistant, language: str, labels: list[str]
) -> None:
    from homeassistant.helpers.translation import async_get_translations

    strings = await async_get_translations(
        hass, language, "entity", {"smart_gulvvarme"}
    )
    prefix = "component.smart_gulvvarme.entity.climate.thermostat.state_attributes.preset_mode.state"
    assert [
        strings[f"{prefix}.{mode}"] for mode in ("none", "low", "medium", "high")
    ] == labels
