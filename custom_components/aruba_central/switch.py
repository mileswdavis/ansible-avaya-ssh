"""Switch platform for Aruba Central (New) integration.

Exposes each WLAN/SSID in a Central group as a switch entity so
automations can enable or disable wireless networks on a schedule
(e.g. disable guest WiFi overnight, enable IoT network only during day).
"""

from __future__ import annotations

import logging

from homeassistant.components.switch import SwitchDeviceClass, SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import ArubaCentralApiError
from .const import DOMAIN
from .coordinator import ArubaCentralWlanCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    core = hass.data[DOMAIN][entry.entry_id]
    coordinator: ArubaCentralWlanCoordinator | None = core.wlan_coordinator
    if coordinator is None:
        return

    tracked: set[str] = set()

    @callback
    def _discover() -> None:
        new_entities = []
        for essid in coordinator.data:
            if essid not in tracked:
                tracked.add(essid)
                new_entities.append(
                    ArubaCentralWlanSwitch(coordinator, essid, core.api_client)
                )
        if new_entities:
            async_add_entities(new_entities)

    _discover()
    coordinator.async_add_listener(_discover)


class ArubaCentralWlanSwitch(CoordinatorEntity[ArubaCentralWlanCoordinator], SwitchEntity):
    """Switch to enable/disable an Aruba Central WLAN (SSID).

    Note: The API field used to toggle the SSID (`disable: true/false`) should
    be verified against your specific Aruba Central firmware version, as the
    field name may vary between AOS-8 IAP and AOS-10 configurations.
    """

    _attr_has_entity_name = True
    _attr_device_class = SwitchDeviceClass.SWITCH
    _attr_icon = "mdi:wifi"

    def __init__(
        self,
        coordinator: ArubaCentralWlanCoordinator,
        essid: str,
        api_client,
    ) -> None:
        super().__init__(coordinator)
        self._essid = essid
        self._api_client = api_client
        safe_id = essid.replace(" ", "_").lower()
        self._attr_unique_id = f"aruba_central_wlan_{safe_id}"
        self._attr_name = essid

    @property
    def _wlan(self) -> dict | None:
        return self.coordinator.data.get(self._essid)

    @property
    def available(self) -> bool:
        return self._wlan is not None

    @property
    def is_on(self) -> bool:
        wlan = self._wlan
        if wlan is None:
            return False
        # Central stores `disable: true` to indicate the SSID is disabled.
        return not wlan.get("disable", False)

    @property
    def extra_state_attributes(self) -> dict:
        wlan = self._wlan
        if wlan is None:
            return {}
        return {
            "essid": self._essid,
            "type": wlan.get("type"),
            "vlan": wlan.get("vlan"),
            "hide_ssid": wlan.get("hide_ssid"),
            "group": self.coordinator.group,
        }

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, f"aruba_central_wlans_{self.coordinator.group}")},
            name=f"Aruba Central WLANs ({self.coordinator.group})",
            manufacturer="HPE Aruba Networking",
        )

    async def async_turn_on(self, **kwargs) -> None:
        await self._set_state(enabled=True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set_state(enabled=False)

    async def _set_state(self, enabled: bool) -> None:
        try:
            await self._api_client.set_wlan_state(
                self.coordinator.group, self._essid, enabled
            )
        except ArubaCentralApiError as err:
            _LOGGER.error(
                "Failed to %s WLAN '%s': %s",
                "enable" if enabled else "disable",
                self._essid,
                err,
            )
            return
        await self.coordinator.async_request_refresh()
