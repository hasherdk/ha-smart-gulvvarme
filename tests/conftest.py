"""Isolated Home Assistant instance with the checkout installed."""

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from homeassistant import bootstrap, config_entries, loader
from homeassistant.core import HomeAssistant


@pytest.fixture
async def hass(tmp_path: Path) -> AsyncIterator[HomeAssistant]:
    (tmp_path / "custom_components").symlink_to(
        Path(__file__).resolve().parents[1] / "custom_components"
    )
    instance = HomeAssistant(str(tmp_path))
    loader.async_setup(instance)
    instance.config.skip_pip = True
    try:
        instance.config_entries = config_entries.ConfigEntries(instance, {})
        await loader.async_get_custom_components(instance)
        assert await bootstrap.async_load_base_functionality(instance)
        await instance.async_start()
        await instance.async_block_till_done()
        yield instance
    finally:
        await instance.async_stop(force=True)
