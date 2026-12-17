"""Isolated Home Assistant instance with the checkout installed."""

import re
from collections.abc import AsyncIterator
from functools import partial
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from aiohttp import ClientResponse
from aioresponses import aioresponses
from homeassistant import bootstrap, config_entries, loader, setup
from homeassistant.core import HomeAssistant

from .helpers import BUILDINGS, KITCHEN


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
        assert await setup.async_setup_component(instance, "network", {})
        await instance.async_start()
        await instance.async_block_till_done()
        yield instance
    finally:
        await instance.async_stop(force=True)


@pytest.fixture
async def write_api() -> AsyncIterator[aioresponses]:
    """Simulate service responses for explicit control tests."""
    # aioresponses does not supply the stream writer required by aiohttp.
    response = partial(ClientResponse, stream_writer=Mock(output_size=0))
    with patch("aioresponses.core.ClientResponse", response), aioresponses() as service:
        yield service


@pytest.fixture
async def api(write_api: aioresponses) -> AsyncIterator[aioresponses]:
    """Fail on any attempted write outside control tests."""
    service = write_api
    # A real key is opaque. Accept room updates even during key rotation
    # so a successful, silently ignored write also fails the test below.
    service.patch(
        re.compile(rf"^{re.escape(BUILDINGS)}/[^/]+/rooms/[^/]+$"),
        payload=KITCHEN,
        repeat=True,
    )
    yield service
    assert all(method == "GET" for method, url in service.requests)
