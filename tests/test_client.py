"""Public client behavior against a simulated service."""

import pytest
from aiohttp import ClientSession
from aioresponses import aioresponses

from custom_components.smart_gulvvarme.client import (
    ApiError,
    AuthenticationError,
    RoomUpdate,
    SmartGulvvarmeClient,
)

from .helpers import BUILDING, BUILDINGS, HOME, KEY, KITCHEN, ROOMS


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


async def test_room_temperatures(api: aioresponses) -> None:
    api.get(
        ROOMS,
        payload=[KITCHEN, {"id": "room-b"}, {"id": "room-c", "current_temperature": 0}],
    )
    async with ClientSession() as session:
        rooms = await SmartGulvvarmeClient(session, KEY).rooms("house-a")
    assert [(r.id, r.name, r.current_temperature) for r in rooms] == [
        ("room-a", "Kitchen", 21.4),
        ("room-b", None, None),
        ("room-c", None, 0),
    ]


@pytest.mark.parametrize(
    "data",
    [
        {},
        [None],
        [{"id": 1}],
        [{"id": "a", "name": 2}],
        [{"id": "a", "current_temperature": True}],
        [{"id": "a", "current_temperature": "22"}],
        [{"id": "a", "power": 1.1}],
        [{"id": "a", "power": -0.1}],
        [{"id": "a", "sensor": {"id": "b", "timestamp": 1}}],
        [{"id": "a", "sensor": {"id": "b", "timestamp": "invalid"}}],
        [{"id": "a", "sensor": {"id": "b", "timestamp": "2026-09-03T11:40:00"}}],
        [{"id": "a", "sensor": []}],
        [{"id": "a", "sensor": {"batt": 91}}],
        [{"id": "a"}, {"id": "a"}],
    ],
)
async def test_invalid_rooms(api: aioresponses, data: object) -> None:
    api.get(ROOMS, payload=data)
    async with ClientSession() as session:
        with pytest.raises(ApiError):
            await SmartGulvvarmeClient(session, KEY).rooms("house-a")


async def test_room_percentages(api: aioresponses) -> None:
    api.get(
        ROOMS,
        payload=[
            {
                **KITCHEN,
                "current_humidity": 47.5,
                "sensor": {"id": "a", "batt": 91},
                "power": 0.5,
                "manual_power": {"enabled": False, "power": 0},
            },
            {"id": "hall", "sensor": None, "power": 0},
            {"id": "bed", "power": 1},
            {"id": "bath", "power": None},
        ],
    )
    async with ClientSession() as session:
        rooms = await SmartGulvvarmeClient(session, KEY).rooms("house-a")
    assert rooms[0].current_humidity == 47.5
    assert rooms[0].battery == 91
    assert rooms[1].battery is None
    assert [r.valve_duty_cycle for r in rooms] == [50, 0, 100, None]


@pytest.mark.parametrize(
    "metadata", [{**HOME, "id": "other"}, {**HOME, "available": 0}]
)
async def test_invalid_gateway(api: aioresponses, metadata: dict) -> None:
    api.get(BUILDING, payload=metadata)
    async with ClientSession() as session:
        with pytest.raises(ApiError):
            await SmartGulvvarmeClient(session, KEY).gateway("house-a")


@pytest.mark.parametrize("target", [6.9, 35.1, float("nan"), False])
async def test_invalid_target(api: aioresponses, target: float) -> None:
    api.get(ROOMS, payload=[KITCHEN])
    async with ClientSession() as session:
        client = SmartGulvvarmeClient(session, KEY)
        [room] = await client.rooms("house-a")
        with pytest.raises(ApiError):
            await client.update_room(
                "house-a", room, RoomUpdate(target_temperature=target)
            )


async def test_conflicting_controls(api: aioresponses) -> None:
    api.get(ROOMS, payload=[{**KITCHEN, "hvac_modes": ["heat", "off"]}])
    async with ClientSession() as session:
        client = SmartGulvvarmeClient(session, KEY)
        [room] = await client.rooms("house-a")
        with pytest.raises(ApiError):
            await client.update_room(
                "house-a", room, RoomUpdate(hvac_mode="heat", manual_enabled=True)
            )
