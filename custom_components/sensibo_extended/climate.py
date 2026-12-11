"""Full HVAC control limited by the active remote's capabilities."""

from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature, HVACMode
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature

from .entity import SensiboEntity, setup_entities

MODES = {"cool": HVACMode.COOL, "heat": HVACMode.HEAT, "fan": HVACMode.FAN_ONLY, "dry": HVACMode.DRY, "auto": HVACMode.HEAT_COOL}


async def async_setup_entry(hass, entry, async_add_entities):
    setup_entities(
        entry, async_add_entities, lambda c, d: [SensiboClimate(c, d)] if c.data[d].get("remoteCapabilities") is not None else []
    )


class SensiboClimate(SensiboEntity, ClimateEntity):
    _attr_name = None

    def __init__(self, coordinator, device_id):
        super().__init__(coordinator, device_id, "climate", None)

    @property
    def state_data(self):
        return self.device.get("acState") or {}

    @property
    def capabilities(self):
        return (self.device.get("remoteCapabilities") or {}).get("modes", {})

    @property
    def mode_caps(self):
        return self.capabilities.get(self.state_data.get("mode"), {})

    @property
    def supported_features(self):
        result = ClimateEntityFeature.TURN_ON | ClimateEntityFeature.TURN_OFF
        for key, feature in (
            ("temperatures", ClimateEntityFeature.TARGET_TEMPERATURE),
            ("fanLevels", ClimateEntityFeature.FAN_MODE),
            ("swing", ClimateEntityFeature.SWING_MODE),
            ("horizontalSwing", ClimateEntityFeature.SWING_HORIZONTAL_MODE),
        ):
            if any(cap.get(key) for cap in self.capabilities.values()):
                result |= feature
        return result

    @property
    def hvac_modes(self):
        return [HVACMode.OFF, *[MODES[k] for k in self.capabilities if k in MODES]]

    @property
    def hvac_mode(self):
        return MODES.get(self.state_data.get("mode"), HVACMode.OFF) if self.state_data.get("on") else HVACMode.OFF

    @property
    def native_temperature_unit(self):
        return (
            UnitOfTemperature.FAHRENHEIT
            if self.state_data.get("temperatureUnit", self.device.get("temperatureUnit")) == "F"
            else UnitOfTemperature.CELSIUS
        )

    @property
    def native_target_temperature(self):
        return self.state_data.get("targetTemperature")

    @property
    def native_current_temperature(self):
        value = (
            (self.device.get("mainMeasurementsSensor") or {}).get("measurements") or self.device.get("measurements") or {}
        ).get("temperature")
        return value * 9 / 5 + 32 if value is not None and self.native_temperature_unit == UnitOfTemperature.FAHRENHEIT else value

    @property
    def current_humidity(self):
        return (
            (self.device.get("mainMeasurementsSensor") or {}).get("measurements") or self.device.get("measurements") or {}
        ).get("humidity")

    @property
    def temperature_values(self):
        return (
            self.mode_caps.get("temperatures", {})
            .get("F" if self.native_temperature_unit == UnitOfTemperature.FAHRENHEIT else "C", {})
            .get("values", [])
        )

    @property
    def min_temp(self):
        return min(self.temperature_values) if self.temperature_values else 16

    @property
    def max_temp(self):
        return max(self.temperature_values) if self.temperature_values else 30

    @property
    def target_temperature_step(self):
        values = sorted(self.temperature_values)
        return min((b - a for a, b in zip(values, values[1:], strict=False) if b > a), default=1)

    @property
    def fan_modes(self):
        return self.mode_caps.get("fanLevels", [])

    @property
    def fan_mode(self):
        return self.state_data.get("fanLevel")

    @property
    def swing_modes(self):
        return self.mode_caps.get("swing", [])

    @property
    def swing_mode(self):
        return self.state_data.get("swing")

    @property
    def swing_horizontal_modes(self):
        return self.mode_caps.get("horizontalSwing", [])

    @property
    def swing_horizontal_mode(self):
        return self.state_data.get("horizontalSwing")

    async def async_set_hvac_mode(self, hvac_mode):
        if hvac_mode == HVACMode.OFF:
            await self.async_turn_off()
        else:
            mode = next(k for k, v in MODES.items() if v == hvac_mode)
            await self.coordinator.command(self.device_id, {"on": True, "mode": mode})

    async def async_set_temperature(self, **kwargs):
        if ATTR_TEMPERATURE in kwargs:
            value = kwargs[ATTR_TEMPERATURE]
            values = self.temperature_values
            if values and min(values) <= value <= max(values):
                value = min(values, key=lambda candidate: abs(candidate - value))
            await self.coordinator.command(self.device_id, {"targetTemperature": value})

    async def async_turn_on(self):
        await self.coordinator.command(self.device_id, {"on": True})

    async def async_turn_off(self):
        await self.coordinator.command(self.device_id, {"on": False})

    async def async_set_fan_mode(self, fan_mode):
        await self.coordinator.command(self.device_id, {"fanLevel": fan_mode})

    async def async_set_swing_mode(self, swing_mode):
        await self.coordinator.command(self.device_id, {"swing": swing_mode})

    async def async_set_swing_horizontal_mode(self, swing_horizontal_mode):
        await self.coordinator.command(self.device_id, {"horizontalSwing": swing_horizontal_mode})
