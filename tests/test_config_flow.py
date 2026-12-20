"""Guided discovery through Home Assistant."""

import re

import pytest
from aioresponses import aioresponses
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from .helpers import BUILDING, BUILDINGS, HOME, KEY, ROOMS


async def test_discover(hass: HomeAssistant, api: aioresponses) -> None:
    api.get(BUILDINGS, payload=[HOME, {"id": "house-b"}])
    api.get(BUILDING, payload=HOME)
    api.get(ROOMS, payload=[])
    flow = hass.config_entries.flow
    result = await flow.async_init("smart_gulvvarme", context={"source": SOURCE_USER})
    assert result["step_id"] == "user"
    result = await flow.async_configure(result["flow_id"], {"api_key": KEY})
    assert result["step_id"] == "building"
    assert KEY not in str(result)
    result = await flow.async_configure(result["flow_id"], {"building_id": "house-a"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Home"
    assert result["result"].unique_id == "house-a"
    assert result["data"] == {"api_key": KEY, "building_id": "house-a"}
    await hass.async_block_till_done()


@pytest.mark.parametrize(
    ("reply", "message"),
    [
        ({"status": 403, "body": KEY}, "invalid_auth"),
        ({"exception": TimeoutError(KEY)}, "cannot_connect"),
        ({"payload": []}, "no_buildings"),
    ],
)
async def test_setup_errors(
    hass: HomeAssistant,
    api: aioresponses,
    caplog: pytest.LogCaptureFixture,
    reply: dict,
    message: str,
) -> None:
    api.get(BUILDINGS, **reply)
    result = await hass.config_entries.flow.async_init(
        "smart_gulvvarme", context={"source": SOURCE_USER}, data={"api_key": KEY}
    )
    assert result["errors"] == {"base": message}
    assert KEY not in str(result)
    assert KEY not in caplog.text


@pytest.mark.parametrize(
    ("language", "label"), [("en", "API key"), ("da", "API-nøgle")]
)
async def test_setup_translations(
    hass: HomeAssistant, language: str, label: str
) -> None:
    from homeassistant.helpers.translation import async_get_translations

    strings = await async_get_translations(
        hass, language, "config", {"smart_gulvvarme"}
    )
    prefix = "component.smart_gulvvarme.config."
    assert strings[prefix + "step.user.data.api_key"] == label
    description = strings[prefix + "step.user.description"]
    assert re.findall(r"\[[^]]+\]\(([^)]+)\)", description) == [
        "https://www.smart-gulvvarme.dk/min-konto/noegler"
    ]
    for choice in (
        ("Kun læse", "Læse og ændre")
        if language == "da"
        else ("Read only", "Read and write")
    ):
        assert choice in description
    assert "buildings:" not in strings[prefix + "error.invalid_auth"]
    assert strings[prefix + "abort.already_configured"]
    assert strings[prefix + "step.never_connected.description"]
    for message in ("invalid_auth", "cannot_connect", "no_buildings"):
        assert strings[prefix + "error." + message]
