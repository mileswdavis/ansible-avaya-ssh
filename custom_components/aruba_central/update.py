"""Update platform for Aruba Central (New) integration.

Creates a firmware update entity per managed device (AP or switch).
Compares each device's installed firmware against the latest version
available in Aruba Central and surfaces the result in the standard
Home Assistant update panel.
"""

from __future__ import annotations

import logging

from homeassistant.components.update import UpdateDeviceClass, UpdateEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import ArubaCentralApiError
from .const import DOMAIN
from .coordinator import ArubaCentralDeviceCoordinator, ArubaCentralFirmwareCoordinator
from .models import ArubaCentralDevice

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    core = hass.data[DOMAIN][entry.entry_id]
    device_coordinator: ArubaCentralDeviceCoordinator | None = core.device_coordinator
    firmware_coordinator: ArubaCentralFirmwareCoordinator | None = core.firmware_coordinator

    if device_coordinator is None or firmware_coordinator is None:
        return

    tracked: set[str] = set()

    @callback
    def _discover() -> None:
        new_entities = []
        for serial in device_coordinator.data:
            if serial not in tracked:
                tracked.add(serial)
                new_entities.append(
                    ArubaCentralFirmwareUpdate(
                        device_coordinator, firmware_coordinator, serial, core.api_client
                    )
                )
        if new_entities:
            async_add_entities(new_entities)

    _discover()
    device_coordinator.async_add_listener(_discover)


class ArubaCentralFirmwareUpdate(CoordinatorEntity[ArubaCentralDeviceCoordinator], UpdateEntity):
    """Firmware update entity for an Aruba Central-managed device."""

    _attr_has_entity_name = True
    _attr_device_class = UpdateDeviceClass.FIRMWARE
    _attr_title = "Firmware"

    def __init__(
        self,
        device_coordinator: ArubaCentralDeviceCoordinator,
        firmware_coordinator: ArubaCentralFirmwareCoordinator,
        serial: str,
        api_client,
    ) -> None:
        super().__init__(device_coordinator)
        self._firmware_coordinator = firmware_coordinator
        self._serial = serial
        self._api_client = api_client
        self._attr_unique_id = f"aruba_central_{serial}_firmware_update"

    @property
    def _device(self) -> ArubaCentralDevice | None:
        return self.coordinator.data.get(self._serial)

    @property
    def available(self) -> bool:
        return self._device is not None

    @property
    def installed_version(self) -> str | None:
        d = self._device
        return d.firmware_version if d else None

    @property
    def latest_version(self) -> str | None:
        d = self._device
        if d is None:
            return None
        return self._firmware_coordinator.data.get(d.device_type)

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

    async def async_install(self, version: str | None, backup: bool, **kwargs) -> None:
        d = self._device
        if d is None:
            return
        target = version or self.latest_version
        if not target:
            _LOGGER.warning("No target firmware version available for %s", self._serial)
            return
        try:
            await self._api_client.upgrade_firmware(self._serial, target)
            _LOGGER.info("Firmware upgrade triggered for %s → %s", self._serial, target)
        except ArubaCentralApiError as err:
            _LOGGER.error("Firmware upgrade failed for %s: %s", self._serial, err)
