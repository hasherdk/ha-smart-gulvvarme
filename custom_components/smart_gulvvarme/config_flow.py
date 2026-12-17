"""Smart Gulvvarme config entry schema."""

from homeassistant.config_entries import ConfigFlow

from .const import DOMAIN


class SmartGulvvarmeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Register the building entry version with Home Assistant."""

    VERSION = 1
