"""DataUpdateCoordinators for Aruba Central devices and clients."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ArubaCentralApiClient, ArubaCentralApiError
from .const import (
    ALERT_SEVERITY_CRITICAL,
    ALERT_SEVERITY_MAJOR,
    ALERT_SEVERITY_MINOR,
    ALERT_SEVERITY_WARNING,
    DEFAULT_SCAN_INTERVAL,
    DEVICE_TYPE_AP,
    DEVICE_TYPE_SWITCH_ARUBA,
    DEVICE_TYPE_SWITCH_CX,
    DOMAIN,
    SCAN_INTERVAL_ALERTS,
    SCAN_INTERVAL_RAPIDS,
    SCAN_INTERVAL_WLANS,
)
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


class ArubaCentralAlertCoordinator(DataUpdateCoordinator[dict[str, int]]):
    """Coordinator that polls unacknowledged alerts from Aruba Central.

    Returns a dict mapping severity label → count of active (unack'd) alerts.
    Unique to Aruba Central — not available in UniFi Network.
    """

    def __init__(self, hass, client: ArubaCentralApiClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_alerts",
            update_interval=timedelta(seconds=SCAN_INTERVAL_ALERTS),
        )
        self._client = client

    async def _async_update_data(self) -> dict[str, int]:
        try:
            notifications = await self._client.get_notifications(ack=False)
        except ArubaCentralApiError as err:
            raise UpdateFailed(f"Aruba Central alerts error: {err}") from err

        counts: dict[str, int] = {
            ALERT_SEVERITY_CRITICAL: 0,
            ALERT_SEVERITY_MAJOR: 0,
            ALERT_SEVERITY_MINOR: 0,
            ALERT_SEVERITY_WARNING: 0,
        }
        for n in notifications:
            severity = n.get("severity", "")
            if severity in counts:
                counts[severity] += 1
        return counts


class ArubaCentralRapidsCoordinator(DataUpdateCoordinator[dict[str, int]]):
    """Coordinator that polls RAPIDS rogue/interfering AP counts.

    Aruba-specific: RAPIDS (Rogue AP Identification and Detection System)
    classifies nearby APs as Rogue, Suspected Rogue, or Interfering.
    Not present in the UniFi ecosystem.
    """

    def __init__(self, hass, client: ArubaCentralApiClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_rapids",
            update_interval=timedelta(seconds=SCAN_INTERVAL_RAPIDS),
        )
        self._client = client

    async def _async_update_data(self) -> dict[str, int]:
        try:
            rogues_data, interfering_data = await asyncio.gather(
                self._client.get_rapids_rogues(),
                self._client.get_rapids_interfering(),
            )
        except ArubaCentralApiError as err:
            raise UpdateFailed(f"Aruba Central RAPIDS error: {err}") from err

        return {
            "rogues": len(rogues_data.get("rogues") or []),
            "suspected_rogues": len(rogues_data.get("suspect_rogues") or []),
            "interfering": len(interfering_data.get("interfering_aps") or []),
        }


class ArubaCentralWlanCoordinator(DataUpdateCoordinator[dict[str, dict]]):
    """Coordinator that polls the WLAN/SSID list for a Central group.

    Keys are WLAN (SSID) names; values are the raw WLAN config dicts.
    Used by WLAN switch entities to reflect and control SSID state.
    """

    def __init__(self, hass, client: ArubaCentralApiClient, group: str) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_wlans",
            update_interval=timedelta(seconds=SCAN_INTERVAL_WLANS),
        )
        self._client = client
        self.group = group

    async def _async_update_data(self) -> dict[str, dict]:
        try:
            wlans = await self._client.get_wlans(self.group)
        except ArubaCentralApiError as err:
            raise UpdateFailed(f"Aruba Central WLAN error: {err}") from err

        return {w["essid"]: w for w in wlans if w.get("essid")}


class ArubaCentralFirmwareCoordinator(DataUpdateCoordinator[dict[str, str]]):
    """Coordinator that resolves the latest available firmware per device type.

    Returns a mapping of device_type → latest_version string so that
    update entities can compare against each device's installed version.
    """

    _DEVICE_TYPES = [DEVICE_TYPE_AP, DEVICE_TYPE_SWITCH_CX, DEVICE_TYPE_SWITCH_ARUBA]

    def __init__(self, hass, client: ArubaCentralApiClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_firmware",
            update_interval=timedelta(hours=4),
        )
        self._client = client

    async def _async_update_data(self) -> dict[str, str]:
        latest: dict[str, str] = {}
        results = await asyncio.gather(
            *[self._client.get_firmware_versions(dt) for dt in self._DEVICE_TYPES],
            return_exceptions=True,
        )
        for dt, result in zip(self._DEVICE_TYPES, results):
            if isinstance(result, Exception):
                _LOGGER.debug("Firmware version fetch failed for %s: %s", dt, result)
                continue
            versions = [v.get("firmware_version", "") for v in result if v.get("firmware_version")]
            if versions:
                latest[dt] = sorted(versions)[-1]
        return latest
