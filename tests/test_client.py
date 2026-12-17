"""Public client behavior against a simulated service."""

import pytest
from aiohttp import ClientSession
from aioresponses import aioresponses

from custom_components.smart_gulvvarme.client import (
    ApiError,
    AuthenticationError,
    SmartGulvvarmeClient,
)

from .helpers import BUILDINGS, HOME, KEY


async def test_discovery(api: aioresponses) -> None:
    api.get(BUILDINGS, payload=[HOME, {"id": "house-b"}])
    async with ClientSession() as session:
        buildings = await SmartGulvvarmeClient(session, KEY).buildings()
    assert [(b.id, b.name) for b in buildings] == [
        ("house-a", "Home"),
        ("house-b", None),
    ]
    [request] = next(iter(api.requests.values()))
    assert request.kwargs["headers"]["x-api-key"] == KEY


@pytest.mark.parametrize("status", [401, 403])
async def test_key_rejected(api: aioresponses, status: int) -> None:
    api.get(BUILDINGS, status=status, body=KEY)
    async with ClientSession() as session:
        with pytest.raises(AuthenticationError) as error:
            await SmartGulvvarmeClient(session, KEY).buildings()
    assert KEY not in str(error.value)


@pytest.mark.parametrize(
    "reply",
    [
        {"status": 404},
        {"status": 500},
        {"status": 302, "headers": {"Location": "https://example.org/"}},
        {"exception": TimeoutError(KEY)},
        {"body": "invalid"},
        {"payload": {}},
        {"payload": [None]},
        {"payload": [{"id": 1}]},
        {"payload": [{"id": "a", "name": 3}]},
    ],
)
async def test_failure_is_safe_and_recoverable(api: aioresponses, reply: dict) -> None:
    api.get(BUILDINGS, **reply)
    api.get(BUILDINGS, payload=[])
    async with ClientSession() as session:
        client = SmartGulvvarmeClient(session, KEY)
        with pytest.raises(ApiError) as error:
            await client.buildings()
        assert not isinstance(error.value, AuthenticationError)
        assert KEY not in str(error.value)
        assert await client.buildings() == []
    assert len(api.requests) == 1
