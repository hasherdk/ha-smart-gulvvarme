"""Discover buildings using a read-only key."""

from typing import Any

import probatio
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_API_KEY
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .client import ApiError, AuthenticationError, SmartGulvvarmeClient
from .const import CONF_BUILDING_ID, DOMAIN


class SmartGulvvarmeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up monitoring for a building."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            self._key = user_input[CONF_API_KEY]
            client = SmartGulvvarmeClient(async_get_clientsession(self.hass), self._key)
            try:
                buildings = await client.buildings()
            except AuthenticationError:
                errors["base"] = "invalid_auth"
            except ApiError:
                errors["base"] = "cannot_connect"
            else:
                if buildings:
                    self._names = {b.id: b.name or b.id for b in buildings}
                    return await self.async_step_building()
                errors["base"] = "no_buildings"
        return self.async_show_form(
            step_id="user",
            errors=errors,
            data_schema=probatio.Schema(
                {
                    probatio.Required(CONF_API_KEY): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD)
                    )
                }
            ),
        )

    async def async_step_building(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            identifier = user_input[CONF_BUILDING_ID]
            await self.async_set_unique_id(identifier)
            return self.async_create_entry(
                title=self._names[identifier],
                data={CONF_API_KEY: self._key, CONF_BUILDING_ID: identifier},
            )
        return self.async_show_form(
            step_id="building",
            data_schema=probatio.Schema(
                {probatio.Required(CONF_BUILDING_ID): probatio.In(self._names)}
            ),
        )
