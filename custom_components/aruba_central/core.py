"""Core class that wires together the API client and coordinators."""

from __future__ import annotations

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import ArubaCentralApiClient
from .const import (
    CONF_BASE_URL,
    CONF_CLIENT_FILTER,
    CONF_CLIENT_ID,
    CONF_CLIENT_SECRET,
    CONF_DEVICE_FILTER,
    CONF_GROUP,
    CONF_MONITOR_ALERTS,
    CONF_MONITOR_CLIENTS,
    CONF_MONITOR_DEVICES,
    CONF_MONITOR_RAPIDS,
    CONF_MONITOR_WLANS,
    CONF_SITE,
)
from .coordinator import (
    ArubaCentralAlertCoordinator,
    ArubaCentralClientCoordinator,
    ArubaCentralDeviceCoordinator,
    ArubaCentralFirmwareCoordinator,
    ArubaCentralRapidsCoordinator,
    ArubaCentralWlanCoordinator,
)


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
        self.alert_coordinator: ArubaCentralAlertCoordinator | None = None
        self.rapids_coordinator: ArubaCentralRapidsCoordinator | None = None
        self.wlan_coordinator: ArubaCentralWlanCoordinator | None = None
        self.firmware_coordinator: ArubaCentralFirmwareCoordinator | None = None

        if config.get(CONF_MONITOR_DEVICES, True):
            self.device_coordinator = ArubaCentralDeviceCoordinator(
                hass, self.api_client, site, group, device_filter
            )
            self.firmware_coordinator = ArubaCentralFirmwareCoordinator(
                hass, self.api_client
            )

        if config.get(CONF_MONITOR_CLIENTS, True):
            self.client_coordinator = ArubaCentralClientCoordinator(
                hass, self.api_client, site, client_filter
            )

        if config.get(CONF_MONITOR_ALERTS, False):
            self.alert_coordinator = ArubaCentralAlertCoordinator(
                hass, self.api_client
            )

        if config.get(CONF_MONITOR_RAPIDS, False):
            self.rapids_coordinator = ArubaCentralRapidsCoordinator(
                hass, self.api_client
            )

        if config.get(CONF_MONITOR_WLANS, False) and group:
            self.wlan_coordinator = ArubaCentralWlanCoordinator(
                hass, self.api_client, group
            )

    async def async_init(self) -> None:
        coordinators = [
            self.device_coordinator,
            self.firmware_coordinator,
            self.client_coordinator,
            self.alert_coordinator,
            self.rapids_coordinator,
            self.wlan_coordinator,
        ]
        for coordinator in coordinators:
            if coordinator is not None:
                await coordinator.async_config_entry_first_refresh()
