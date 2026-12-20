"""Synthetic vendor data for the simulated service."""

import asyncio
from unittest.mock import patch

from homeassistant.core import HomeAssistant

BUILDINGS = "https://api.smart-gulvvarme.dk/v1/buildings"
TEMP = "sensor.kitchen_temperature"
CLIMATE = "climate.kitchen"
KEY = "synthetic-read-write-key"
HOME = {
    "id": "house-a",
    "name": "Home",
    "available": True,
    "last_seen": "2026-09-03T11:42:00.000Z",
}
BUILDING = f"{BUILDINGS}/house-a"
ROOMS = f"{BUILDING}/rooms"
KITCHEN = {"id": "room-a", "name": "Kitchen", "current_temperature": 21.4}


async def advance(hass: HomeAssistant, seconds: int) -> None:
    """Run timers due at an offset from real time, then restore the clock."""
    now = hass.loop.time
    with patch.object(hass.loop, "time", lambda: now() + seconds):
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        await hass.async_block_till_done()
