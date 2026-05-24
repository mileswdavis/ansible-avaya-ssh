"""Aruba Central (New) API client with OAuth2 token management."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

import aiohttp

from .const import (
    API_APS_PATH,
    API_CLIENTS_PATH,
    API_DEVICE_ACTION_PATH,
    API_FIRMWARE_UPGRADE_PATH,
    API_FIRMWARE_VERSIONS_PATH,
    API_NOTIFICATIONS_PATH,
    API_RAPIDS_INTERFERING_PATH,
    API_RAPIDS_ROGUES_PATH,
    API_SITES_PATH,
    API_SWITCHES_PATH,
    API_TOKEN_PATH,
    API_WLAN_PATH,
    API_WLANS_PATH,
    TOKEN_EXPIRY_BUFFER,
)

_LOGGER = logging.getLogger(__name__)

_PAGE_LIMIT = 100


class ArubaCentralAuthError(Exception):
    """Raised when authentication with Aruba Central fails."""


class ArubaCentralApiError(Exception):
    """Raised when an Aruba Central API call fails."""


class ArubaCentralApiClient:
    """Async HTTP client for the Aruba Central (New) REST API.

    Handles OAuth2 client-credentials token acquisition and transparent
    refresh so callers never need to deal with token lifecycle.
    """

    def __init__(
        self,
        session: aiohttp.ClientSession,
        base_url: str,
        client_id: str,
        client_secret: str,
    ) -> None:
        self._session = session
        self._base_url = base_url.rstrip("/")
        self._client_id = client_id
        self._client_secret = client_secret
        self._access_token: str | None = None
        self._token_expires_at: float = 0.0
        self._lock = asyncio.Lock()

    # ------------------------------------------------------------------
    # Token management
    # ------------------------------------------------------------------

    async def _ensure_token(self) -> None:
        async with self._lock:
            if self._access_token and time.monotonic() < self._token_expires_at:
                return
            await self._fetch_token()

    async def _fetch_token(self) -> None:
        url = self._base_url + API_TOKEN_PATH
        payload = {
            "client_id": self._client_id,
            "client_secret": self._client_secret,
            "grant_type": "client_credentials",
        }
        try:
            async with self._session.post(url, json=payload) as resp:
                if resp.status == 401:
                    raise ArubaCentralAuthError("Invalid client_id or client_secret")
                if resp.status != 200:
                    text = await resp.text()
                    raise ArubaCentralAuthError(
                        f"Token request failed ({resp.status}): {text}"
                    )
                data = await resp.json()
        except aiohttp.ClientError as err:
            raise ArubaCentralAuthError(f"Cannot reach Aruba Central: {err}") from err

        self._access_token = data.get("access_token")
        expires_in = int(data.get("expires_in", 7200))
        self._token_expires_at = time.monotonic() + expires_in - TOKEN_EXPIRY_BUFFER
        _LOGGER.debug("Aruba Central token acquired, expires in %ds", expires_in)

    def _auth_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._access_token}"}

    # ------------------------------------------------------------------
    # Generic helpers
    # ------------------------------------------------------------------

    async def _get(self, path: str, params: dict | None = None) -> dict:
        await self._ensure_token()
        url = self._base_url + path
        try:
            async with self._session.get(
                url, headers=self._auth_headers(), params=params
            ) as resp:
                if resp.status == 401:
                    # Token may have been invalidated externally; retry once.
                    async with self._lock:
                        self._access_token = None
                    await self._ensure_token()
                    async with self._session.get(
                        url, headers=self._auth_headers(), params=params
                    ) as retry_resp:
                        retry_resp.raise_for_status()
                        return await retry_resp.json()
                resp.raise_for_status()
                return await resp.json()
        except aiohttp.ClientResponseError as err:
            raise ArubaCentralApiError(f"API error {err.status} for {path}") from err
        except aiohttp.ClientError as err:
            raise ArubaCentralApiError(f"Connection error for {path}: {err}") from err

    async def _post(self, path: str, payload: dict) -> dict:
        await self._ensure_token()
        url = self._base_url + path
        try:
            async with self._session.post(
                url, headers=self._auth_headers(), json=payload
            ) as resp:
                resp.raise_for_status()
                return await resp.json()
        except aiohttp.ClientResponseError as err:
            raise ArubaCentralApiError(f"API error {err.status} for {path}") from err
        except aiohttp.ClientError as err:
            raise ArubaCentralApiError(f"Connection error for {path}: {err}") from err

    async def _paginate(self, path: str, key: str, extra_params: dict | None = None) -> list[dict]:
        results: list[dict] = []
        offset = 0
        while True:
            params = {"limit": _PAGE_LIMIT, "offset": offset, **(extra_params or {})}
            data = await self._get(path, params)
            page = data.get(key) or []
            results.extend(page)
            if len(page) < _PAGE_LIMIT:
                break
            offset += _PAGE_LIMIT
        return results

    # ------------------------------------------------------------------
    # Public API methods
    # ------------------------------------------------------------------

    async def get_sites(self) -> list[dict]:
        return await self._paginate(API_SITES_PATH, "sites")

    async def get_aps(self, site: str | None = None, group: str | None = None) -> list[dict]:
        extra: dict[str, Any] = {}
        if site:
            extra["site"] = site
        if group:
            extra["group"] = group
        return await self._paginate(API_APS_PATH, "aps", extra)

    async def get_switches(self, site: str | None = None, group: str | None = None) -> list[dict]:
        extra: dict[str, Any] = {}
        if site:
            extra["site"] = site
        if group:
            extra["group"] = group
        return await self._paginate(API_SWITCHES_PATH, "switches", extra)

    async def get_clients(self, site: str | None = None) -> list[dict]:
        extra: dict[str, Any] = {}
        if site:
            extra["site"] = site
        return await self._paginate(API_CLIENTS_PATH, "clients", extra)

    async def reboot_device(self, serial: str) -> dict:
        path = API_DEVICE_ACTION_PATH.format(serial=serial)
        return await self._post(path, {"action": "reboot"})

    async def test_connection(self) -> bool:
        """Verify credentials and connectivity; raises ArubaCentralAuthError on failure."""
        await self._fetch_token()
        return True

    # ------------------------------------------------------------------
    # Alerts / notifications
    # ------------------------------------------------------------------

    async def get_notifications(
        self,
        ack: bool | None = None,
        severity: str | None = None,
        limit: int = 500,
    ) -> list[dict]:
        params: dict[str, Any] = {"limit": limit}
        if ack is not None:
            params["ack"] = str(ack).lower()
        if severity:
            params["severity"] = severity
        data = await self._get(API_NOTIFICATIONS_PATH, params)
        return data.get("notifications") or []

    # ------------------------------------------------------------------
    # RAPIDS (Rogue AP detection)
    # ------------------------------------------------------------------

    async def get_rapids_rogues(self) -> dict:
        """Returns counts of rogue and suspected-rogue APs."""
        data = await self._get(API_RAPIDS_ROGUES_PATH, {"limit": 1000})
        return data

    async def get_rapids_interfering(self) -> dict:
        """Returns list of interfering APs."""
        data = await self._get(API_RAPIDS_INTERFERING_PATH, {"limit": 1000})
        return data

    # ------------------------------------------------------------------
    # WLAN / SSID management
    # ------------------------------------------------------------------

    async def get_wlans(self, group_name: str) -> list[dict]:
        path = API_WLANS_PATH.format(group_name=group_name)
        data = await self._get(path)
        return data.get("wlans") or []

    async def set_wlan_state(self, group_name: str, wlan_name: str, enabled: bool) -> dict:
        path = API_WLAN_PATH.format(group_name=group_name, wlan_name=wlan_name)
        # Aruba Central uses `disable: true` to disable an SSID in the WLAN body.
        # Verify field name against your Central version if behaviour is unexpected.
        return await self._post(path, {"disable": not enabled})

    # ------------------------------------------------------------------
    # Firmware
    # ------------------------------------------------------------------

    async def get_firmware_versions(self, device_type: str) -> list[dict]:
        """Returns available firmware versions for a given device type."""
        data = await self._get(
            API_FIRMWARE_VERSIONS_PATH, {"device_type": device_type}
        )
        return data.get("firmware") or []

    async def upgrade_firmware(self, serial: str, firmware_version: str) -> dict:
        return await self._post(
            API_FIRMWARE_UPGRADE_PATH,
            {"serial": serial, "firmware_version": firmware_version},
        )
