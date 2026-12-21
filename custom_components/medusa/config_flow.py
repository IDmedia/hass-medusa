"""Config flow for the Medusa integration."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import (
    CONF_API_KEY,
    CONF_HOST,
    CONF_NAME,
    CONF_PORT,
    CONF_PROTOCOL,
    CONF_SSL,
    CONF_TOKEN,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
import voluptuous as vol

from . import create_client
from .api import MedusaAuthError, MedusaError
from .const import (
    CONF_FOLDER,
    CONF_SORT,
    CONF_WEB_ROOT,
    DEFAULT_HOST,
    DEFAULT_NAME,
    DEFAULT_PORT,
    DEFAULT_SORT,
    DOMAIN,
    SORT_OPTIONS,
)

_LOGGER = logging.getLogger(__name__)

PASSWORD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


def _schema(defaults: Mapping[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, DEFAULT_HOST)): str,
            vol.Required(
                CONF_PORT, default=int(defaults.get(CONF_PORT, DEFAULT_PORT))
            ): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
            vol.Required(CONF_SSL, default=defaults.get(CONF_SSL, False)): bool,
            vol.Optional(
                CONF_WEB_ROOT,
                description={"suggested_value": defaults.get(CONF_WEB_ROOT, "")},
            ): str,
            vol.Required(CONF_API_KEY): PASSWORD,
        }
    )


class MedusaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Medusa."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> MedusaOptionsFlow:
        """Return the options flow."""
        return MedusaOptionsFlow()

    async def _async_test(self, data: Mapping[str, Any]) -> str | None:
        """Return an error key, or None if Medusa answers."""
        try:
            await create_client(self.hass, dict(data)).async_get_schedule()
        except MedusaAuthError:
            return "invalid_auth"
        except MedusaError:
            return "cannot_connect"
        except Exception:
            _LOGGER.exception("Unexpected error")
            return "unknown"
        return None

    def _free_folder(self, wanted: str) -> str:
        """Return `wanted`, or `wanted_2`, `wanted_3` ... if another entry uses it.

        Each entry deletes images in its folder that aren't in its own schedule,
        so two entries must never share one.
        """
        used = {
            entry.data.get(CONF_FOLDER, DEFAULT_NAME)
            for entry in self.hass.config_entries.async_entries(DOMAIN)
        }
        folder, number = wanted, 2
        while folder in used:
            folder = f"{wanted}_{number}"
            number += 1
        return folder

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle setup by the user."""
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_WEB_ROOT] = user_input.get(CONF_WEB_ROOT, "").strip()
            self._async_abort_entries_match(
                {
                    CONF_HOST: user_input[CONF_HOST],
                    CONF_PORT: user_input[CONF_PORT],
                    CONF_WEB_ROOT: user_input[CONF_WEB_ROOT],
                }
            )
            if not (error := await self._async_test(user_input)):
                return self.async_create_entry(
                    title="Medusa",
                    data={**user_input, CONF_FOLDER: self._free_folder(DEFAULT_NAME)},
                    options={CONF_SORT: DEFAULT_SORT},
                )
            errors["base"] = error

        return self.async_show_form(
            step_id="user", data_schema=_schema(user_input or {}), errors=errors
        )

    async def async_step_import(self, import_data: dict[str, Any]) -> ConfigFlowResult:
        """Import a sensor from configuration.yaml."""
        name = import_data.get(CONF_NAME, DEFAULT_NAME)
        data = {
            CONF_HOST: import_data[CONF_HOST],
            CONF_PORT: int(import_data[CONF_PORT]),
            CONF_SSL: import_data.get(CONF_PROTOCOL, "http").lower() == "https",
            CONF_WEB_ROOT: import_data.get(CONF_WEB_ROOT, ""),
            CONF_API_KEY: import_data[CONF_TOKEN],
            CONF_FOLDER: name,
        }
        self._async_abort_entries_match(
            {
                CONF_HOST: data[CONF_HOST],
                CONF_PORT: data[CONF_PORT],
                CONF_WEB_ROOT: data[CONF_WEB_ROOT],
            }
        )
        # Keeps the folder of the YAML setup, unless another entry already uses it.
        data[CONF_FOLDER] = self._free_folder(name)
        # Not tested: Medusa may be down right now; setup will retry.
        return self.async_create_entry(
            title=name,
            data=data,
            options={CONF_SORT: import_data.get(CONF_SORT, DEFAULT_SORT)},
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the connection settings."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_WEB_ROOT] = user_input.get(CONF_WEB_ROOT, "").strip()
            if not (error := await self._async_test(user_input)):
                return self.async_update_reload_and_abort(
                    entry, data_updates=user_input
                )
            errors["base"] = error
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_schema(user_input or entry.data),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Ask for a new API key when the old one is rejected."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Enter a new API key."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**entry.data, **user_input}
            if not (error := await self._async_test(data)):
                return self.async_update_reload_and_abort(
                    entry, data_updates=user_input
                )
            errors["base"] = error
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_API_KEY): PASSWORD}),
            errors=errors,
        )


class MedusaOptionsFlow(OptionsFlow):
    """Options of Medusa."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        current = self.config_entry.options.get(CONF_SORT, DEFAULT_SORT)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SORT, default=current): SelectSelector(
                        SelectSelectorConfig(
                            options=SORT_OPTIONS,
                            mode=SelectSelectorMode.LIST,
                            translation_key=CONF_SORT,
                        )
                    )
                }
            ),
        )
