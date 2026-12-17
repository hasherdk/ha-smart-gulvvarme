"""API key replacement through Home Assistant."""

import pytest
from aioresponses import aioresponses
from homeassistant.config_entries import SOURCE_RECONFIGURE, SOURCE_USER, ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from .helpers import BUILDINGS, HOME, KEY

NEW_KEY = "synthetic-replacement"


@pytest.fixture
async def configured(hass: HomeAssistant, api: aioresponses) -> ConfigEntry:
    api.get(BUILDINGS, payload=[HOME, {"id": "house-b"}])
    flow = hass.config_entries.flow
    result = await flow.async_init(
        "smart_gulvvarme", context={"source": SOURCE_USER}, data={"api_key": KEY}
    )
    result = await flow.async_configure(result["flow_id"], {"building_id": HOME["id"]})
    await hass.async_block_till_done()
    return result["result"]


async def test_rotation(
    hass: HomeAssistant, api: aioresponses, configured: ConfigEntry
) -> None:
    flow = hass.config_entries.flow
    result = await flow.async_init(
        configured.domain,
        context={"source": SOURCE_RECONFIGURE, "entry_id": configured.entry_id},
    )
    assert result["step_id"] == "reconfigure"
    api.get(BUILDINGS, payload=[{"id": "house-b"}, HOME])
    result = await flow.async_configure(result["flow_id"], {"api_key": NEW_KEY})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert hass.config_entries.async_entries(configured.domain) == [configured]
    assert configured.unique_id == HOME["id"]
    assert configured.data == {"api_key": NEW_KEY, "building_id": HOME["id"]}


@pytest.mark.parametrize(
    ("response", "error"),
    [
        ({"status": 403, "body": NEW_KEY}, "invalid_auth"),
        ({"exception": TimeoutError(NEW_KEY)}, "cannot_connect"),
        ({"payload": [{"id": "house-b"}]}, "no_access"),
        ({"payload": []}, "no_access"),
    ],
)
async def test_failed_reauth(
    hass: HomeAssistant,
    api: aioresponses,
    configured: ConfigEntry,
    caplog: pytest.LogCaptureFixture,
    response: dict,
    error: str,
) -> None:
    configured.async_start_reauth(hass)
    await hass.async_block_till_done()
    [result] = hass.config_entries.flow.async_progress_by_handler(configured.domain)
    assert result["step_id"] == "reauth_confirm"
    api.get(BUILDINGS, **response)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"api_key": NEW_KEY}
    )
    assert result["errors"] == {"base": error}
    assert configured.data == {"api_key": KEY, "building_id": HOME["id"]}
    for secret in (KEY, NEW_KEY):
        assert secret not in str(result)
        assert secret not in caplog.text


@pytest.mark.parametrize(
    ("language", "label"), [("en", "New API key"), ("da", "Ny API-nøgle")]
)
async def test_key_replacement_translations(
    hass: HomeAssistant, language: str, label: str
) -> None:
    from homeassistant.helpers.translation import async_get_translations

    strings = await async_get_translations(
        hass, language, "config", {"smart_gulvvarme"}
    )
    prefix = "component.smart_gulvvarme.config."
    for step in ("reconfigure", "reauth_confirm"):
        assert strings[f"{prefix}step.{step}.data.api_key"] == label
    assert strings[prefix + "error.no_access"]
