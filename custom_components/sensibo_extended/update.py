"""Firmware availability, without an unverified firmware installation endpoint."""

from homeassistant.components.update import UpdateDeviceClass, UpdateEntity
from homeassistant.const import EntityCategory

from .entity import SensiboEntity, setup_entities


async def async_setup_entry(hass, entry, async_add_entities):
    setup_entities(entry, async_add_entities, lambda c, d: [SensiboUpdate(c, d, "fw_ver_available", "Firmware")])


class SensiboUpdate(SensiboEntity, UpdateEntity):
    _attr_device_class = UpdateDeviceClass.FIRMWARE
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def installed_version(self):
        return self.device.get("firmwareVersion")

    @property
    def latest_version(self):
        return self.device.get("currentlyAvailableFirmwareVersion") or self.installed_version

    @property
    def extra_state_attributes(self):
        return {"update_managed_by": "Sensibo", "manual_install_supported": False}
