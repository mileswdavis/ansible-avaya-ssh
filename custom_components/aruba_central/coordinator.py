"""DataUpdateCoordinators for Aruba Central devices and clients."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ArubaCentralApiClient, ArubaCentralApiError
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN
from .models import ArubaCentralClient, ArubaCentralDevice

_LOGGER = logging.getLogger(__name__)


class ArubaCentralDeviceCoordinator(DataUpdateCoordinator[dict[str, ArubaCentralDevice]]):
    """Coordinator that polls APs and switches from Aruba Central."""

    def __init__(
        self,
        hass,
        client: ArubaCentralApiClient,
        site: str | None,
        group: str | None,
        device_filter: str,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_devices",
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self._client = client
        self._site = site
        self._group = group
        self._filter = device_filter.lower() if device_filter else ""

    async def _async_update_data(self) -> dict[str, ArubaCentralDevice]:
        try:
            aps_raw, switches_raw = await asyncio.gather(
                self._client.get_aps(site=self._site, group=self._group),
                self._client.get_switches(site=self._site, group=self._group),
            )
        except ArubaCentralApiError as err:
            raise UpdateFailed(f"Aruba Central API error: {err}") from err

        devices: dict[str, ArubaCentralDevice] = {}
        for raw in [*aps_raw, *switches_raw]:
            device = ArubaCentralDevice.from_api(raw)
            if not device.serial:
                continue
            if self._filter and self._filter not in device.name.lower():
                continue
            devices[device.serial] = device

        return devices


class ArubaCentralClientCoordinator(DataUpdateCoordinator[dict[str, ArubaCentralClient]]):
    """Coordinator that polls connected clients from Aruba Central."""

    def __init__(
        self,
        hass,
        client: ArubaCentralApiClient,
        site: str | None,
        client_filter: str,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_clients",
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self._client = client
        self._site = site
        self._filter = client_filter.lower() if client_filter else ""
        self.known_clients: dict[str, ArubaCentralClient] = {}

    async def _async_update_data(self) -> dict[str, ArubaCentralClient]:
        try:
            raw_clients = await self._client.get_clients(site=self._site)
        except ArubaCentralApiError as err:
            raise UpdateFailed(f"Aruba Central API error: {err}") from err

        current: dict[str, ArubaCentralClient] = {}
        for raw in raw_clients:
            client = ArubaCentralClient.from_api(raw)
            if not client.mac_address:
                continue
            if self._filter:
                name = (client.name or "").lower()
                if self._filter not in name and self._filter not in client.mac_address.lower():
                    continue
            current[client.mac_address] = client
            self.known_clients[client.mac_address] = client

        return current
