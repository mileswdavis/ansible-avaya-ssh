"""Config flow for Aruba Central (New) integration."""

from __future__ import annotations

import logging
from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import ArubaCentralApiClient, ArubaCentralAuthError, ArubaCentralApiError
from .const import (
    CONF_BASE_URL,
    CONF_CLIENT_ID,
    CONF_CLIENT_SECRET,
    CONF_GROUP,
    CONF_MONITOR_ALERTS,
    CONF_MONITOR_CLIENTS,
    CONF_MONITOR_DEVICES,
    CONF_MONITOR_RAPIDS,
    CONF_MONITOR_WLANS,
    CONF_SITE,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)

STEP_CREDENTIALS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_BASE_URL, default="https://apigw-prod2.central.arubanetworks.com"): TextSelector(
            TextSelectorConfig(type=TextSelectorType.URL)
        ),
        vol.Required(CONF_CLIENT_ID): TextSelector(),
        vol.Required(CONF_CLIENT_SECRET): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
    }
)

STEP_FEATURES_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_MONITOR_DEVICES, default=True): bool,
        vol.Required(CONF_MONITOR_CLIENTS, default=True): bool,
        vol.Required(CONF_MONITOR_ALERTS, default=False): bool,
        vol.Required(CONF_MONITOR_RAPIDS, default=False): bool,
        vol.Required(CONF_MONITOR_WLANS, default=False): bool,
        vol.Optional(CONF_GROUP, default=""): TextSelector(),
    }
)


class ArubaCentralConfigFlow(ConfigFlow, domain=DOMAIN):
    """Multi-step config flow: credentials → site → features."""

    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._sites: list[dict] = []
        self._api_client: ArubaCentralApiClient | None = None

    async def async_step_user(self, user_input: dict | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            session = async_get_clientsession(self.hass)
            client = ArubaCentralApiClient(
                session=session,
                base_url=user_input[CONF_BASE_URL],
                client_id=user_input[CONF_CLIENT_ID],
                client_secret=user_input[CONF_CLIENT_SECRET],
            )
            try:
                await client.test_connection()
                self._sites = await client.get_sites()
            except ArubaCentralAuthError:
                errors["base"] = "invalid_auth"
            except ArubaCentralApiError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected error during Aruba Central setup")
                errors["base"] = "unknown"
            else:
                self._data.update(user_input)
                self._api_client = client
                return await self.async_step_site()

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_CREDENTIALS_SCHEMA,
            errors=errors,
        )

    async def async_step_site(self, user_input: dict | None = None):
        errors: dict[str, str] = {}

        if user_input is not None:
            chosen = user_input.get(CONF_SITE, "")
            if chosen and chosen != "__all__":
                self._data[CONF_SITE] = chosen
            else:
                self._data[CONF_SITE] = None
            return await self.async_step_features()

        site_options = [SelectOptionDict(value="__all__", label="All sites")]
        for s in self._sites:
            site_id = str(s.get("id", ""))
            site_name = s.get("name") or site_id
            site_options.append(SelectOptionDict(value=site_id, label=site_name))

        schema = vol.Schema(
            {
                vol.Required(CONF_SITE, default="__all__"): SelectSelector(
                    SelectSelectorConfig(options=site_options, mode=SelectSelectorMode.DROPDOWN)
                )
            }
        )
        return self.async_show_form(step_id="site", data_schema=schema, errors=errors)

    async def async_step_features(self, user_input: dict | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            no_base = not user_input.get(CONF_MONITOR_DEVICES) and not user_input.get(CONF_MONITOR_CLIENTS)
            wlans_no_group = user_input.get(CONF_MONITOR_WLANS) and not user_input.get(CONF_GROUP, "").strip()
            if no_base:
                errors["base"] = "no_feature_selected"
            elif wlans_no_group:
                errors[CONF_GROUP] = "group_required_for_wlans"
            else:
                self._data.update(user_input)
                title = f"Aruba Central ({self._data.get(CONF_SITE) or 'All Sites'})"
                return self.async_create_entry(title=title, data=self._data)

        return self.async_show_form(
            step_id="features",
            data_schema=STEP_FEATURES_SCHEMA,
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> "ArubaCentralOptionsFlow":
        return ArubaCentralOptionsFlow(config_entry)


class ArubaCentralOptionsFlow(OptionsFlow):
    """Options flow for post-install filter configuration."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        self._config_entry = config_entry

    async def async_step_init(self, user_input: dict | None = None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        from .const import CONF_CLIENT_FILTER, CONF_DEVICE_FILTER

        current = self._config_entry.options
        schema = vol.Schema(
            {
                vol.Optional(CONF_DEVICE_FILTER, default=current.get(CONF_DEVICE_FILTER, "")): TextSelector(),
                vol.Optional(CONF_CLIENT_FILTER, default=current.get(CONF_CLIENT_FILTER, "")): TextSelector(),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
