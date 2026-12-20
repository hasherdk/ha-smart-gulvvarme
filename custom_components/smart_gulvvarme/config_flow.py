"""Discover buildings and configure room control."""

from typing import Any

import probatio
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_API_KEY
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .client import ApiError, AuthenticationError, SmartGulvvarmeClient
from .const import CONF_BUILDING_ID, CONF_ENABLE_CONTROL, DOMAIN


class SmartGulvvarmeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up monitoring for a building."""

    VERSION = 1
    _enable_control = True

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlowWithReload:
        return ControlOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._async_key_form("user", user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._async_key_form(
            "reconfigure", user_input, self._get_reconfigure_entry()
        )

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._async_key_form(
            "reauth_confirm", user_input, self._get_reauth_entry()
        )

    async def _async_key_form(
        self,
        step_id: str,
        user_input: dict[str, Any] | None,
        entry: ConfigEntry | None = None,
    ) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            if entry is None:
                self._enable_control = user_input.get(
                    CONF_ENABLE_CONTROL, self._enable_control
                )
            self._key = user_input[CONF_API_KEY]
            client = SmartGulvvarmeClient(async_get_clientsession(self.hass), self._key)
            try:
                buildings = await client.buildings()
            except AuthenticationError:
                errors["base"] = "invalid_auth"
            except ApiError:
                errors["base"] = "cannot_connect"
            else:
                if entry is not None:
                    if any(b.id == entry.data[CONF_BUILDING_ID] for b in buildings):
                        return self.async_update_reload_and_abort(
                            entry, data_updates={CONF_API_KEY: self._key}
                        )
                    errors["base"] = "no_access"
                elif buildings:
                    self._never_connected = {
                        b.id for b in buildings if b.never_connected
                    }
                    self._names = {b.id: b.name or b.id for b in buildings}
                    return await self.async_step_building()
                else:
                    errors["base"] = "no_buildings"
        fields: dict[Any, Any] = {
            probatio.Required(CONF_API_KEY): TextSelector(
                TextSelectorConfig(type=TextSelectorType.PASSWORD)
            )
        }
        if entry is None:
            fields[
                probatio.Required(CONF_ENABLE_CONTROL, default=self._enable_control)
            ] = bool
        return self.async_show_form(
            step_id=step_id,
            errors=errors,
            description_placeholders={
                "api_key_url": "https://www.smart-gulvvarme.dk/min-konto/noegler"
            },
            data_schema=probatio.Schema(fields),
        )

    async def async_step_building(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is None and len(self._names) == 1:
            user_input = {CONF_BUILDING_ID: next(iter(self._names))}
        if user_input is not None:
            identifier = user_input[CONF_BUILDING_ID]
            await self.async_set_unique_id(identifier)
            self._abort_if_unique_id_configured()
            if identifier in self._never_connected:
                return await self.async_step_never_connected()
            return self._create_building_entry(identifier)
        return self.async_show_form(
            step_id="building",
            data_schema=probatio.Schema(
                {probatio.Required(CONF_BUILDING_ID): probatio.In(self._names)}
            ),
        )

    async def async_step_never_connected(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is None:
            return self.async_show_form(
                step_id="never_connected", data_schema=probatio.Schema({})
            )
        assert self.unique_id is not None
        self._abort_if_unique_id_configured()
        return self._create_building_entry(self.unique_id)

    def _create_building_entry(self, identifier: str) -> ConfigFlowResult:
        return self.async_create_entry(
            title=self._names[identifier],
            data={CONF_API_KEY: self._key, CONF_BUILDING_ID: identifier},
            options={CONF_ENABLE_CONTROL: self._enable_control},
        )


class ControlOptionsFlow(OptionsFlowWithReload):
    """Enable room controls independently for each building."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=probatio.Schema(
                {
                    probatio.Required(
                        CONF_ENABLE_CONTROL,
                        default=self.config_entry.options.get(CONF_ENABLE_CONTROL)
                        is True,
                    ): bool,
                }
            ),
        )
