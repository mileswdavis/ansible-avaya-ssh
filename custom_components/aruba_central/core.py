"""Core class that wires together the API client and coordinators."""

from __future__ import annotations

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import ArubaCentralApiClient
from .const import (
    CONF_BASE_URL,
    CONF_CLIENT_ID,
    CONF_CLIENT_SECRET,
    CONF_CLIENT_FILTER,
    CONF_DEVICE_FILTER,
    CONF_MONITOR_CLIENTS,
    CONF_MONITOR_DEVICES,
    CONF_SITE,
    CONF_GROUP,
)
from .coordinator import ArubaCentralClientCoordinator, ArubaCentralDeviceCoordinator


class ArubaCentralCore:
    """Top-level object stored in hass.data[DOMAIN][entry_id]."""

    def __init__(self, hass: HomeAssistant, config: dict) -> None:
        self._hass = hass
        self._config = config

        session = async_get_clientsession(hass)
        self.api_client = ArubaCentralApiClient(
            session=session,
            base_url=config[CONF_BASE_URL],
            client_id=config[CONF_CLIENT_ID],
            client_secret=config[CONF_CLIENT_SECRET],
        )

        site = config.get(CONF_SITE)
        group = config.get(CONF_GROUP)
        device_filter = config.get(CONF_DEVICE_FILTER, "")
        client_filter = config.get(CONF_CLIENT_FILTER, "")

        self.device_coordinator: ArubaCentralDeviceCoordinator | None = None
        self.client_coordinator: ArubaCentralClientCoordinator | None = None

        if config.get(CONF_MONITOR_DEVICES, True):
            self.device_coordinator = ArubaCentralDeviceCoordinator(
                hass, self.api_client, site, group, device_filter
            )

        if config.get(CONF_MONITOR_CLIENTS, True):
            self.client_coordinator = ArubaCentralClientCoordinator(
                hass, self.api_client, site, client_filter
            )

    async def async_init(self) -> None:
        if self.device_coordinator:
            await self.device_coordinator.async_config_entry_first_refresh()
        if self.client_coordinator:
            await self.client_coordinator.async_config_entry_first_refresh()
