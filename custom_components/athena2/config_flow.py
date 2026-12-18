"""Set up a printer and edit its polling options."""

from __future__ import annotations

from typing import Any

import aiohttp

try:
    import probatio as vol
except ImportError:  # Older Home Assistant releases
    import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import AthenaClient, validate_host
from .const import (
    CONF_CAMERA_FPS,
    CONF_SCAN_INTERVAL,
    DEFAULT_CAMERA_FPS,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_CAMERA_FPS,
    MAX_SCAN_INTERVAL,
    MIN_CAMERA_FPS,
    MIN_SCAN_INTERVAL,
)


def _options(defaults: dict[str, Any]) -> dict:
    return {
        vol.Optional(
            CONF_SCAN_INTERVAL,
            default=defaults.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        ): vol.All(
            vol.Coerce(int), vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL)
        ),
        vol.Optional(
            CONF_CAMERA_FPS, default=defaults.get(CONF_CAMERA_FPS, DEFAULT_CAMERA_FPS)
        ): vol.All(
            vol.Coerce(float), vol.Range(min=MIN_CAMERA_FPS, max=MAX_CAMERA_FPS)
        ),
    }


class Athena2ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Retain the v1 entry schema and host-based identity."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                host = validate_host(user_input[CONF_HOST].strip())
                await self.async_set_unique_id(host)
                self._abort_if_unique_id_configured()
                client = AthenaClient(
                    async_get_clientsession(self.hass), host, user_input[CONF_PORT]
                )
                await client.status()
            except (TimeoutError, aiohttp.ClientError):
                errors["base"] = "cannot_connect"
            except ValueError:
                errors["base"] = "invalid_data"
            else:
                return self.async_create_entry(
                    title=f"Athena II ({host})", data={**user_input, CONF_HOST: host}
                )
        return self.async_show_form(
            step_id="user",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST): str,
                    vol.Optional(CONF_PORT, default=DEFAULT_PORT): vol.All(
                        vol.Coerce(int), vol.Range(min=1, max=65535)
                    ),
                    **_options(user_input or {}),
                }
            ),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return AthenaOptionsFlow()


class AthenaOptionsFlow(config_entries.OptionsFlowWithReload):
    """Apply new intervals by reloading this entry only."""

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        entry = self.config_entry
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(_options({**entry.data, **entry.options})),
        )
