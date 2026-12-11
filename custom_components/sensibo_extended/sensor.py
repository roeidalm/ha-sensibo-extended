"""Measurements, filter maintenance and explicitly sourced usage statistics."""

from datetime import UTC, datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory

from .entity import SensiboEntity, setup_entities
from .models import timestamp

SENSORS = {
    "temperature": ("Temperature", "temperature", "°C"),
    "humidity": ("Humidity", "humidity", "%"),
    "feels_like": ("Temperature feels like", "temperature", "°C"),
    "co2": ("AirQ CO2", "carbon_dioxide", "ppm"),
    "tvoc": ("AirQ TVOC", "volatile_organic_compounds_parts", "ppb"),
    "pm25": ("PM2.5", "pm25", "µg/m³"),
    "etoh": ("Ethanol", None, "ppm"),
    "iaq": ("Air quality", None, None),
    "rssi": ("Signal strength", "signal_strength", "dBm"),
    "filter_last_reset": ("Filter last reset", "timestamp", None),
    "filter_hours": ("Filter usage", "duration", "h"),
    "filter_percent": ("Filter usage percentage", None, "%"),
    "runtime_hours": ("AC on time", "duration", "h"),
    "energy_kwh": ("Estimated energy", "energy", "kWh"),
    "measured_energy_kwh": ("Measured energy", "energy", "kWh"),
    "energy_cost": ("Energy cost", "monetary", None),
    "remote_flavor": ("Remote profile", None, None),
    "climate_react_low": ("Climate React low temperature threshold", "temperature", "°C"),
    "climate_react_high": ("Climate React high temperature threshold", "temperature", "°C"),
    "climate_react_type": ("Climate React type", None, None),
    "timer_time": ("Timer end time", "timestamp", None),
}


async def async_setup_entry(hass, entry, async_add_entities):
    def factory(c, d):
        measurements = c.data[d].get("measurements") or {}
        for key in SENSORS:
            if key in {"pm25", "co2", "tvoc", "etoh", "iaq", "rssi"} and measurements.get(key) is None:
                continue
            yield SensiboSensor(c, d, key)

    setup_entities(entry, async_add_entities, factory)


class SensiboSensor(SensiboEntity, SensorEntity):
    def __init__(self, c, d, key):
        name, device_class, unit = SENSORS[key]
        super().__init__(c, d, key, name)
        if key in {"co2", "tvoc"}:
            self._attr_unique_id = f"{d}-airq_{key}"
        self._attr_device_class = SensorDeviceClass(device_class) if device_class else None
        self._attr_native_unit_of_measurement = c.hass.config.currency if key == "energy_cost" else unit
        if key in {"runtime_hours", "energy_kwh", "measured_energy_kwh"}:
            self._attr_state_class = SensorStateClass.TOTAL_INCREASING
        elif unit is not None and device_class not in {"timestamp", "monetary"}:
            self._attr_state_class = SensorStateClass.MEASUREMENT
        if key in {"rssi", "remote_flavor"}:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self):
        key = self.key
        measurement = self.device.get("measurements") or {}
        filters = self.device.get("filtersCleaning") or {}
        smart = self.device.get("smartMode") or {}
        if key == "feels_like":
            return measurement.get("feelsLike")
        if key == "filter_last_reset":
            ts = timestamp(filters.get("lastFiltersCleanTime")) or self.local.get("last_cleaned")
            return datetime.fromtimestamp(ts, UTC) if ts is not None else None
        if key == "filter_hours":
            value = filters.get("acOnSecondsSinceLastFiltersClean", self.local.get("filter_seconds"))
            return round(value / 3600, 2) if value is not None else None
        if key == "filter_percent":
            value = filters.get("acOnSecondsSinceLastFiltersClean", self.local.get("filter_seconds"))
            limit = filters.get("filtersCleanSecondsThreshold") or (self.local.get("filter_hours") or 0) * 3600
            return round(value * 100 / limit, 1) if value is not None and limit else None
        if key == "runtime_hours":
            return round(self.local.get("runtime_seconds", 0) / 3600, 3)
        if key in {"energy_kwh", "measured_energy_kwh", "energy_cost"}:
            source_key = (
                "measured_energy_kwh"
                if key == "energy_cost" and self.local.get("power_entity")
                else "energy_kwh"
                if key == "energy_cost"
                else key
            )
            value = self.local.get(source_key)
            if key == "energy_cost":
                tariff = self.local.get("tariff")
                value = value * tariff if value is not None and tariff is not None else None
            return round(value, 4) if value is not None else None
        if key == "remote_flavor":
            return self.device.get("remoteFlavor")
        if key.startswith("climate_react_"):
            return smart.get(
                {
                    "climate_react_low": "lowTemperatureThreshold",
                    "climate_react_high": "highTemperatureThreshold",
                    "climate_react_type": "type",
                }[key]
            )
        if key == "timer_time":
            timer = self.device.get("timer") or {}
            ts = timestamp(timer.get("time") or timer.get("targetTime"))
            return datetime.fromtimestamp(ts, UTC) if ts else None
        return measurement.get(key)

    @property
    def extra_state_attributes(self):
        if self.key in {"energy_kwh", "measured_energy_kwh", "energy_cost"}:
            return {
                "source": "power_sensor"
                if self.key == "measured_energy_kwh" or (self.key == "energy_cost" and self.local.get("power_entity"))
                else "estimated",
                "power_entity": self.local.get("power_entity"),
                "rated_watts": self.local.get("rated_watts"),
            }
        if self.key == "runtime_hours":
            return {"source": "local", "measurement": "AC commanded on; not compressor runtime"}
        if self.key.startswith("filter_"):
            return {"source": "sensibo" if self.device.get("filtersCleaning") else "estimated"}
        return None
