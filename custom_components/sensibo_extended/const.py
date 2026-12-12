"""Shared constants."""

DOMAIN = "sensibo_extended"
NAME = "Sensibo Extended"
VERSION = "0.1.0-beta.10"
API_ROOT = "https://home.sensibo.com/api"
PLATFORMS = ["climate", "sensor", "binary_sensor", "button", "number", "select", "switch", "update"]
DEFAULT_RETENTION = 365
HISTORY_METRICS = frozenset(
    {
        "temperature",
        "humidity",
        "feelsLike",
        "co2",
        "tvoc",
        "pm25",
        "etoh",
        "iaq",
        "rssi",
        "batteryVoltage",
        "runtime_hours",
        "energy_kwh",
        "measured_energy_kwh",
    }
)
MEASUREMENT_KEYS = ("temperature", "humidity", "feelsLike", "co2", "tvoc", "pm25", "etoh", "iaq", "rssi", "batteryVoltage")
PRIVATE_KEYS = frozenset(
    {
        "api_key",
        "apiKey",
        "sessionid",
        "csrftoken",
        "cookies",
        "password",
        "accessPoint",
        "qrId",
        "macAddress",
        "serial",
        "location",
        "organization",
        "users",
        "shareDevice",
    }
)
