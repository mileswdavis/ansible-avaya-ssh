"""Device tracker platform for Aruba Central (New) integration."""

from __future__ import annotations

import logging

from homeassistant.components.device_tracker import SourceType, TrackerEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ArubaCentralClientCoordinator
from .models import ArubaCentralClient

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    core = hass.data[DOMAIN][entry.entry_id]
    coordinator: ArubaCentralClientCoordinator | None = core.client_coordinator
    if coordinator is None:
        return

    tracked: set[str] = set()

    @callback
    def _discover() -> None:
        new_entities = []
        for mac in coordinator.data:
            if mac not in tracked:
                tracked.add(mac)
                new_entities.append(ArubaCentralClientTracker(coordinator, mac))
        if new_entities:
            async_add_entities(new_entities)

    _discover()
    coordinator.async_add_listener(_discover)


class ArubaCentralClientTracker(CoordinatorEntity[ArubaCentralClientCoordinator], TrackerEntity):
    """Tracks presence of a client connected to the Aruba Central network."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_source_type = SourceType.ROUTER

    def __init__(self, coordinator: ArubaCentralClientCoordinator, mac: str) -> None:
        super().__init__(coordinator)
        self._mac = mac
        self._attr_unique_id = f"aruba_central_client_{mac.replace(':', '_')}_tracker"

    @property
    def _client(self) -> ArubaCentralClient | None:
        return coordinator_client(self.coordinator, self._mac)

    @property
    def is_connected(self) -> bool:
        return self._mac in self.coordinator.data

    @property
    def name(self) -> str:
        client = self._client
        return client.name or self._mac if client else self._mac

    @property
    def ip_address(self) -> str | None:
        client = self._client
        return client.ip_address if client else None

    @property
    def mac_address(self) -> str:
        return self._mac

    @property
    def device_info(self) -> DeviceInfo:
        client = self._client
        return DeviceInfo(
            identifiers={(DOMAIN, self._mac)},
            name=client.name or self._mac if client else self._mac,
            connections={("mac", self._mac)},
        )

    @property
    def extra_state_attributes(self) -> dict:
        client = self._client
        if client is None:
            return {}
        attrs: dict = {
            "mac_address": client.mac_address,
            "client_type": client.client_type,
            "connection_type": client.connection_type,
            "associated_device": client.associated_device,
            "site": client.site,
            "network": client.network,
        }
        if client.last_seen is not None:
            attrs["last_seen"] = client.last_seen
        if client.signal_db is not None:
            attrs["signal_db"] = client.signal_db
        return attrs


def coordinator_client(coordinator: ArubaCentralClientCoordinator, mac: str) -> ArubaCentralClient | None:
    return coordinator.known_clients.get(mac)
