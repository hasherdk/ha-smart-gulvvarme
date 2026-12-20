"""API key replacement through Home Assistant."""

import pytest
from aioresponses import aioresponses
from homeassistant.config_entries import (
    SOURCE_REAUTH,
    SOURCE_RECONFIGURE,
    SOURCE_USER,
    ConfigEntry,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry
from yarl import URL

from .helpers import (
    BUILDING,
    BUILDINGS,
    CLIMATE,
    HOME,
    KEY,
    KITCHEN,
    PERMISSIONS,
    ROOMS,
    TEMP,
    advance,
    assert_key_guidance,
)

NEW_KEY = "synthetic-replacement"


@pytest.fixture
async def configured(hass: HomeAssistant, api: aioresponses) -> ConfigEntry:
    api.get(BUILDINGS, payload=[HOME, {"id": "house-b"}])
    api.get(BUILDING, payload=HOME, repeat=True)
    api.get(ROOMS, payload=[KITCHEN])
    flow = hass.config_entries.flow
    result = await flow.async_init(
        "smart_gulvvarme",
        context={"source": SOURCE_USER},
        data={"api_key": KEY, "enable_control": False},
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
    api.get(ROOMS, payload=[KITCHEN])
    result = await flow.async_configure(result["flow_id"], {"api_key": NEW_KEY})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert hass.config_entries.async_entries(configured.domain) == [configured]
    assert configured.options == {"enable_control": False}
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
    hass: HomeAssistant, configured: ConfigEntry, language: str, label: str
) -> None:
    from homeassistant.helpers.translation import async_get_translations

    strings = await async_get_translations(
        hass, language, "config", {"smart_gulvvarme"}
    )
    prefix = "component.smart_gulvvarme.config."
    for source, step in (
        (SOURCE_RECONFIGURE, "reconfigure"),
        (SOURCE_REAUTH, "reauth_confirm"),
    ):
        form = await hass.config_entries.flow.async_init(
            configured.domain,
            context={"source": source, "entry_id": configured.entry_id},
        )
        assert form["step_id"] == step
        assert form["data_schema"] is not None
        assert form["data_schema"]({"api_key": NEW_KEY}) == {"api_key": NEW_KEY}
        assert strings[f"{prefix}step.{step}.data.api_key"] == label
        assert_key_guidance(
            language,
            strings[f"{prefix}step.{step}.description"],
            form["description_placeholders"],
        )
    assert strings[prefix + "error.no_access"]


async def test_recover_revoked_key(
    hass: HomeAssistant,
    api: aioresponses,
    configured: ConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    registry = entity_registry.async_get(hass)
    original = registry.async_get(TEMP)
    assert original and original.device_id
    flow = hass.config_entries.flow
    api.get(ROOMS, exception=TimeoutError(KEY))
    await advance(hass, 62)
    assert not flow.async_progress_by_handler(configured.domain)

    api.get(ROOMS, status=403, body=KEY)
    await advance(hass, 125)
    [prompt] = flow.async_progress_by_handler(configured.domain)
    assert prompt["step_id"] == "reauth_confirm"
    assert KEY not in str(prompt)
    api.get(BUILDINGS, payload=[HOME])
    api.get(ROOMS, payload=[{**KITCHEN, "current_temperature": 22.7}])
    result = await flow.async_configure(prompt["flow_id"], {"api_key": NEW_KEY})
    assert result["reason"] == "reauth_successful"
    assert configured.options == {"enable_control": False}
    await hass.async_block_till_done()
    for url in (BUILDINGS, BUILDING, ROOMS):
        assert (
            api.requests["GET", URL(url)][-1].kwargs["headers"]["x-api-key"] == NEW_KEY
        )
    current = registry.async_get(TEMP)
    assert (
        current
        and current.id == original.id
        and current.device_id == original.device_id
    )
    state = hass.states.get(TEMP)
    assert state and state.state == "22.7"
    assert KEY not in caplog.text
    assert NEW_KEY not in caplog.text


async def set_control(hass: HomeAssistant, entry: ConfigEntry, enabled: bool) -> None:
    flow = hass.config_entries.options
    result = await flow.async_init(entry.entry_id)
    assert result["step_id"] == "init"
    result = await flow.async_configure(result["flow_id"], {"enable_control": enabled})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()


async def test_control_opt_in(
    hass: HomeAssistant, api: aioresponses, configured: ConfigEntry
) -> None:
    registry = entity_registry.async_get(hass)
    original = registry.async_get(TEMP)
    assert original and original.device_id
    assert hass.states.get(CLIMATE) is None
    assert not hass.states.async_entity_ids("switch")
    assert not hass.states.async_entity_ids("number")
    api.get(ROOMS, payload=[{**KITCHEN, "hvac_mode": "heat"}], repeat=True)
    for enabled in (True, False, True):
        await set_control(hass, configured, enabled)
        assert configured.unique_id == HOME["id"]
        current = registry.async_get(TEMP)
        assert (
            current
            and current.id == original.id
            and current.device_id == original.device_id
        )
        state = hass.states.get(CLIMATE)
        if enabled:
            assert state and state.state == "heat"
        else:
            assert state is None or state.state == "unavailable"


@pytest.mark.parametrize(
    ("language", "label"), [("en", "Enable room control"), ("da", "Aktivér rumstyring")]
)
async def test_control_translations(
    hass: HomeAssistant, language: str, label: str
) -> None:
    from homeassistant.helpers.translation import async_get_translations

    strings = await async_get_translations(
        hass, language, "options", {"smart_gulvvarme"}
    )
    prefix = "component.smart_gulvvarme.options.step.init."
    assert strings[prefix + "data.enable_control"] == label
    _, permission = PERMISSIONS[language]
    assert permission in strings[prefix + "description"]
    errors = await async_get_translations(
        hass, language, "exceptions", {"smart_gulvvarme"}
    )
    assert (
        permission
        in errors["component.smart_gulvvarme.exceptions.write_denied.message"]
    )
