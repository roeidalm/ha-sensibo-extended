"""Native entities with stable Sensibo unique IDs and runtime capability updates."""

from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


def setup_entities(entry, add, factory):
    coordinator = entry.runtime_data
    seen = set()

    def discover():
        entities = []
        for device_id in coordinator.data:
            for entity in factory(coordinator, device_id):
                if entity.unique_id not in seen:
                    seen.add(entity.unique_id)
                    entities.append(entity)
        if entities:
            add(entities)

    entry.async_on_unload(coordinator.async_add_listener(discover))
    discover()


class SensiboEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, device_id, key, name):
        super().__init__(coordinator)
        self.device_id = device_id
        self._attr_unique_id = device_id if key == "climate" else f"{device_id}-{key}"
        self._attr_name = name
        self.key = key

    @property
    def device(self):
        return self.coordinator.data.get(self.device_id, {})

    @property
    def local(self):
        return self.coordinator.state["devices"].get(self.device_id, {})

    @property
    def device_info(self):
        device = self.device
        return DeviceInfo(
            identifiers={(DOMAIN, self.device_id)},
            connections={(CONNECTION_NETWORK_MAC, device["macAddress"])} if device.get("macAddress") else set(),
            manufacturer="Sensibo",
            name=(device.get("room") or {}).get("name", "Sensibo"),
            model=device.get("productModel"),
            sw_version=device.get("firmwareVersion"),
            hw_version=device.get("firmwareType"),
            serial_number=device.get("serial"),
            configuration_url="homeassistant://sensibo-extended",
        )

    @property
    def available(self):
        return self.coordinator.last_update_success and bool((self.device.get("connectionStatus") or {}).get("isAlive"))
