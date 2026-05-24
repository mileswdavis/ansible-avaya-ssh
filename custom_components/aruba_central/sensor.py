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

from .const import DOMAIN, STATUS_UP
from .coordinator import ArubaCentralDeviceCoordinator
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
    coordinator: ArubaCentralDeviceCoordinator | None = core.device_coordinator
    if coordinator is None:
        return

    tracked: set[str] = set()

    @callback
    def _discover() -> None:
        new_entities = []
        for serial, device in coordinator.data.items():
            if serial not in tracked:
                tracked.add(serial)
                for desc in DEVICE_SENSORS:
                    new_entities.append(ArubaCentralSensor(coordinator, serial, desc))
        if new_entities:
            async_add_entities(new_entities)

    _discover()
    coordinator.async_add_listener(_discover)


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
