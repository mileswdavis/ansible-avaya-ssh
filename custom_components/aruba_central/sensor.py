"""Sensor platform for Aruba Central (New) integration."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Callable

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfDataRate
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ALERT_SEVERITY_CRITICAL,
    ALERT_SEVERITY_MAJOR,
    ALERT_SEVERITY_MINOR,
    ALERT_SEVERITY_WARNING,
    DOMAIN,
)
from .coordinator import (
    ArubaCentralAlertCoordinator,
    ArubaCentralDeviceCoordinator,
    ArubaCentralRapidsCoordinator,
)
from .models import ArubaCentralDevice

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class ArubaSensorDescription(SensorEntityDescription):
    value_fn: Callable[[ArubaCentralDevice], object] = lambda _: None


DEVICE_SENSORS: tuple[ArubaSensorDescription, ...] = (
    ArubaSensorDescription(
        key="status",
        translation_key="status",
        icon="mdi:lan-connect",
        value_fn=lambda d: d.status,
    ),
    ArubaSensorDescription(
        key="cpu_utilization",
        translation_key="cpu_utilization",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:cpu-64-bit",
        value_fn=lambda d: d.cpu_utilization,
    ),
    ArubaSensorDescription(
        key="mem_utilization",
        translation_key="mem_utilization",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:memory",
        value_fn=lambda d: d.mem_utilization,
    ),
    ArubaSensorDescription(
        key="uplink_bps",
        translation_key="uplink_bps",
        native_unit_of_measurement=UnitOfDataRate.BITS_PER_SECOND,
        device_class=SensorDeviceClass.DATA_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:upload-network",
        value_fn=lambda d: d.uplink_bps,
    ),
    ArubaSensorDescription(
        key="num_clients",
        translation_key="num_clients",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:account-multiple",
        value_fn=lambda d: d.num_clients,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    core = hass.data[DOMAIN][entry.entry_id]
    entities: list = []

    # --- Device sensors ---
    device_coordinator: ArubaCentralDeviceCoordinator | None = core.device_coordinator
    if device_coordinator is not None:
        tracked: set[str] = set()

        @callback
        def _discover_devices() -> None:
            new_entities = []
            for serial in device_coordinator.data:
                if serial not in tracked:
                    tracked.add(serial)
                    for desc in DEVICE_SENSORS:
                        new_entities.append(
                            ArubaCentralSensor(device_coordinator, serial, desc)
                        )
            if new_entities:
                async_add_entities(new_entities)

        _discover_devices()
        device_coordinator.async_add_listener(_discover_devices)

    # --- RAPIDS sensors (Aruba-specific: rogue/interfering AP counts) ---
    rapids_coordinator: ArubaCentralRapidsCoordinator | None = core.rapids_coordinator
    if rapids_coordinator is not None:
        entities += [
            ArubaCentralRapidsSensor(rapids_coordinator, "rogues", "mdi:shield-alert"),
            ArubaCentralRapidsSensor(rapids_coordinator, "suspected_rogues", "mdi:shield-half-full"),
            ArubaCentralRapidsSensor(rapids_coordinator, "interfering", "mdi:wifi-alert"),
        ]

    # --- Alert count sensors ---
    alert_coordinator: ArubaCentralAlertCoordinator | None = core.alert_coordinator
    if alert_coordinator is not None:
        for severity in (
            ALERT_SEVERITY_CRITICAL,
            ALERT_SEVERITY_MAJOR,
            ALERT_SEVERITY_MINOR,
            ALERT_SEVERITY_WARNING,
        ):
            entities.append(ArubaCentralAlertSensor(alert_coordinator, severity))

    if entities:
        async_add_entities(entities)


class ArubaCentralSensor(CoordinatorEntity[ArubaCentralDeviceCoordinator], SensorEntity):
    """A sensor representing one metric of an Aruba Central device."""

    entity_description: ArubaSensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ArubaCentralDeviceCoordinator,
        serial: str,
        description: ArubaSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._serial = serial
        self._attr_unique_id = f"aruba_central_{serial}_{description.key}"

    @property
    def _device(self) -> ArubaCentralDevice | None:
        return self.coordinator.data.get(self._serial)

    @property
    def available(self) -> bool:
        return self._device is not None

    @property
    def native_value(self):
        if self._device is None:
            return None
        return self.entity_description.value_fn(self._device)

    @property
    def device_info(self) -> DeviceInfo:
        d = self._device
        return DeviceInfo(
            identifiers={(DOMAIN, self._serial)},
            name=d.name if d else self._serial,
            manufacturer="HPE Aruba Networking",
            model=d.model if d else None,
            sw_version=d.firmware_version if d else None,
        )

    @property
    def extra_state_attributes(self) -> dict:
        d = self._device
        if d is None:
            return {}
        return {
            "serial": d.serial,
            "mac_address": d.mac_address,
            "ip_address": d.ip_address,
            "site": d.site,
            "group": d.group,
            "device_type": d.device_type,
            "labels": d.labels,
        }


class ArubaCentralRapidsSensor(CoordinatorEntity[ArubaCentralRapidsCoordinator], SensorEntity):
    """Count of rogue, suspected-rogue, or interfering APs detected by RAPIDS.

    Aruba-specific: RAPIDS (Rogue AP Identification and Detection System)
    has no equivalent in the UniFi Network API.
    """

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "APs"

    def __init__(
        self,
        coordinator: ArubaCentralRapidsCoordinator,
        key: str,
        icon: str,
    ) -> None:
        super().__init__(coordinator)
        self._key = key
        self._attr_unique_id = f"aruba_central_rapids_{key}"
        self._attr_icon = icon
        self._attr_translation_key = f"rapids_{key}"

    @property
    def native_value(self) -> int:
        return self.coordinator.data.get(self._key, 0)

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, "aruba_central_security")},
            name="Aruba Central Security",
            manufacturer="HPE Aruba Networking",
        )


class ArubaCentralAlertSensor(CoordinatorEntity[ArubaCentralAlertCoordinator], SensorEntity):
    """Count of unacknowledged alerts at a given severity level."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "alerts"
    _attr_icon = "mdi:bell-alert"

    _SEVERITY_ICONS = {
        "Critical": "mdi:bell-cancel",
        "Major": "mdi:bell-alert",
        "Minor": "mdi:bell-ring",
        "Warning": "mdi:bell-outline",
    }

    def __init__(
        self,
        coordinator: ArubaCentralAlertCoordinator,
        severity: str,
    ) -> None:
        super().__init__(coordinator)
        self._severity = severity
        self._attr_unique_id = f"aruba_central_alert_{severity.lower()}"
        self._attr_icon = self._SEVERITY_ICONS.get(severity, "mdi:bell")
        self._attr_translation_key = f"alert_{severity.lower()}"

    @property
    def native_value(self) -> int:
        return self.coordinator.data.get(self._severity, 0)

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, "aruba_central_security")},
            name="Aruba Central Security",
            manufacturer="HPE Aruba Networking",
        )
