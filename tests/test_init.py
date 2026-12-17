"""Integration lifecycle."""

from types import MappingProxyType

from homeassistant.config_entries import SOURCE_USER, ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant


async def test_load_and_unload(hass: HomeAssistant) -> None:
    entry = ConfigEntry(
        domain="smart_gulvvarme",
        title="Home",
        unique_id="home",
        data={},
        version=1,
        minor_version=1,
        source=SOURCE_USER,
        options={},
        discovery_keys=MappingProxyType({}),
        subentries_data=None,
    )
    await hass.config_entries.async_add(entry)
    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
