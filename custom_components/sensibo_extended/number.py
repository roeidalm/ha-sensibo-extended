"""Calibration and local estimate settings."""

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError

from .api import SensiboError
from .entity import SensiboEntity, setup_entities

NUMBERS = {
    "calibration_temp": ("Temperature calibration", -10, 10, 0.1, "°C"),
    "calibration_hum": ("Humidity calibration", -30, 30, 1, "%"),
    "filter_hours": ("Local filter cleaning interval", 1, 10000, 1, "h"),
    "rated_watts": ("Estimated running power", 0, 50000, 1, "W"),
    "tariff": ("Electricity price per kWh", 0, 100, 0.01, None),
}


async def async_setup_entry(hass, entry, async_add_entities):
    setup_entities(entry, async_add_entities, lambda c, d: [SensiboNumber(c, d, k) for k in NUMBERS])


class SensiboNumber(SensiboEntity, NumberEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX

    def __init__(self, c, d, key):
        name, low, high, step, unit = NUMBERS[key]
        super().__init__(c, d, key, name)
        self._attr_native_min_value, self._attr_native_max_value = low, high
        self._attr_native_step, self._attr_native_unit_of_measurement = step, unit

    @property
    def native_value(self):
        if self.key.startswith("calibration_"):
            return (self.device.get("sensorsCalibration") or {}).get(
                "temperature" if self.key == "calibration_temp" else "humidity"
            )
        return self.local.get(self.key)

    async def async_set_native_value(self, value):
        if self.coordinator.client.read_only:
            raise HomeAssistantError("This connection is in observation mode")
        if not self.native_min_value <= value <= self.native_max_value:
            raise HomeAssistantError("Value is outside the supported range")
        if self.key.startswith("calibration_"):
            try:
                await self.coordinator.client.calibration(
                    self.device_id, "temperature" if self.key == "calibration_temp" else "humidity", value
                )
                await self.coordinator.refresh_device(self.device_id)
            except SensiboError as error:
                raise HomeAssistantError(str(error)) from error
        else:
            self.coordinator.state["devices"].setdefault(self.device_id, {})[self.key] = value
            await self.coordinator.save()
            self.coordinator.async_update_listeners()
