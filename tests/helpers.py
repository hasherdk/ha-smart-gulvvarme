"""Synthetic vendor data for the simulated service."""

BUILDINGS = "https://api.smart-gulvvarme.dk/v1/buildings"
KEY = "synthetic-read-key"
HOME = {
    "id": "house-a",
    "name": "Home",
    "available": True,
    "last_seen": "2026-09-03T11:42:00.000Z",
}
BUILDING = f"{BUILDINGS}/house-a"
ROOMS = f"{BUILDING}/rooms"
KITCHEN = {"id": "room-a", "name": "Kitchen", "current_temperature": 21.4}
