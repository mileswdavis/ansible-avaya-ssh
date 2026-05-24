"""Aruba Central (New) Home Assistant integration."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .api import ArubaCentralAuthError
from .const import DOMAIN, PLATFORMS
from .core import ArubaCentralCore

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    config = {**entry.data, **entry.options}

    core = ArubaCentralCore(hass, config)
    try:
        await core.async_init()
    except ArubaCentralAuthError as err:
        raise ConfigEntryNotReady(f"Authentication failed: {err}") from err

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = core

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unloaded


async def async_remove_config_entry_device(
    hass: HomeAssistant, config_entry: ConfigEntry, device_entry
) -> bool:
    core: ArubaCentralCore = hass.data[DOMAIN][config_entry.entry_id]
    device_id = next(iter(device_entry.identifiers), (None, None))[1]

    if core.device_coordinator and device_id in core.device_coordinator.data:
        return False
    if core.client_coordinator and device_id in core.client_coordinator.known_clients:
        return False
    return True
