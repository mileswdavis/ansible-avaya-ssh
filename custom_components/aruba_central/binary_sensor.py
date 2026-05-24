"""Binary sensor platform for Aruba Central (New) integration.

Surfaces active unacknowledged alerts as binary sensors so automations
can react immediately to Critical or Major network events — a capability
with no direct equivalent in the UniFi Network ecosystem.
"""

from __future__ import annotations

import logging

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ALERT_SEVERITY_CRITICAL, ALERT_SEVERITY_MAJOR, DOMAIN
from .coordinator import ArubaCentralAlertCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    core = hass.data[DOMAIN][entry.entry_id]
    coordinator: ArubaCentralAlertCoordinator | None = core.alert_coordinator
    if coordinator is None:
        return

    async_add_entities(
        [
            ArubaCentralAlertBinarySensor(coordinator, ALERT_SEVERITY_CRITICAL),
            ArubaCentralAlertBinarySensor(coordinator, ALERT_SEVERITY_MAJOR),
        ]
    )


class ArubaCentralAlertBinarySensor(
    CoordinatorEntity[ArubaCentralAlertCoordinator], BinarySensorEntity
):
    """Binary sensor that is ON when there are unacknowledged alerts at a given severity."""

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    _ICONS = {
        ALERT_SEVERITY_CRITICAL: "mdi:alert-circle",
        ALERT_SEVERITY_MAJOR: "mdi:alert",
    }

    def __init__(
        self,
        coordinator: ArubaCentralAlertCoordinator,
        severity: str,
    ) -> None:
        super().__init__(coordinator)
        self._severity = severity
        self._attr_unique_id = f"aruba_central_has_{severity.lower()}_alert"
        self._attr_icon = self._ICONS.get(severity, "mdi:alert")
        self._attr_translation_key = f"has_{severity.lower()}_alert"

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.get(self._severity, 0) > 0

    @property
    def extra_state_attributes(self) -> dict:
        return {"count": self.coordinator.data.get(self._severity, 0)}

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, "aruba_central_security")},
            name="Aruba Central Security",
            manufacturer="HPE Aruba Networking",
        )
