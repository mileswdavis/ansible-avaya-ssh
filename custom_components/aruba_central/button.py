"""Button platform for Aruba Central (New) integration."""

from __future__ import annotations

import logging

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import ArubaCentralApiError
from .const import DOMAIN, STATUS_UP
from .coordinator import ArubaCentralDeviceCoordinator
from .models import ArubaCentralDevice

_LOGGER = logging.getLogger(__name__)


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
        for serial in coordinator.data:
            if serial not in tracked:
                tracked.add(serial)
                new_entities.append(ArubaCentralRebootButton(coordinator, serial, core.api_client))
        if new_entities:
            async_add_entities(new_entities)

    _discover()
    coordinator.async_add_listener(_discover)


class ArubaCentralRebootButton(CoordinatorEntity[ArubaCentralDeviceCoordinator], ButtonEntity):
    """Button to reboot an Aruba Central-managed device."""

    _attr_has_entity_name = True
    _attr_translation_key = "reboot"
    _attr_icon = "mdi:restart"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: ArubaCentralDeviceCoordinator, serial: str, api_client) -> None:
        super().__init__(coordinator)
        self._serial = serial
        self._api_client = api_client
        self._attr_unique_id = f"aruba_central_{serial}_reboot"

    @property
    def _device(self) -> ArubaCentralDevice | None:
        return self.coordinator.data.get(self._serial)

    @property
    def available(self) -> bool:
        d = self._device
        return d is not None and d.status == STATUS_UP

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

    async def async_press(self) -> None:
        try:
            await self._api_client.reboot_device(self._serial)
        except ArubaCentralApiError as err:
            _LOGGER.error("Failed to reboot device %s: %s", self._serial, err)
            return
        await self.coordinator.async_request_refresh()
