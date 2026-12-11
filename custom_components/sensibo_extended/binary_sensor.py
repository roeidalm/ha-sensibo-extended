"""Connectivity and filter cleaning status."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory

from .entity import SensiboEntity, setup_entities


async def async_setup_entry(hass, entry, async_add_entities):
    setup_entities(
        entry, async_add_entities, lambda c, d: [SensiboBinary(c, d, "filter_clean"), SensiboBinary(c, d, "connectivity")]
    )


class SensiboBinary(SensiboEntity, BinarySensorEntity):
    def __init__(self, c, d, key):
        super().__init__(c, d, key, "Filter clean required" if key == "filter_clean" else "Connectivity")
        self._attr_device_class = (
            BinarySensorDeviceClass.PROBLEM if key == "filter_clean" else BinarySensorDeviceClass.CONNECTIVITY
        )
        if key == "connectivity":
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self):
        return self.coordinator.last_update_success if self.key == "connectivity" else super().available

    @property
    def is_on(self):
        if self.key == "connectivity":
            return bool((self.device.get("connectionStatus") or {}).get("isAlive"))
        filters = self.device.get("filtersCleaning") or {}
        if "shouldCleanFilters" in filters:
            return filters["shouldCleanFilters"]
        limit = self.local.get("filter_hours")
        return self.local.get("filter_seconds", 0) >= limit * 3600 if limit else None
