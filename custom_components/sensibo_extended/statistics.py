"""Publish completed local hourly measurements to HA's supported Recorder API."""

from datetime import UTC, datetime

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import StatisticMeanType
from homeassistant.components.recorder.statistics import async_add_external_statistics
from homeassistant.util import slugify

from .const import DOMAIN

# Counters are already native TOTAL_INCREASING entities. Do not fabricate old
# compressor runtime/energy or overwrite statistics belonging to the old entity.
METRICS = {
    "temperature": ("°C", "temperature"),
    "feelsLike": ("°C", "temperature"),
    "humidity": ("%", None),
    "co2": ("ppm", None),
    "tvoc": ("ppb", None),
    "pm25": ("µg/m³", None),
    "etoh": ("ppm", None),
    "iaq": (None, None),
    "rssi": ("dBm", None),
    "batteryVoltage": ("mV", "voltage"),
}


async def publish_statistics(coordinator, device_id, *, full=False):
    """Reimport overlapping completed hours idempotently; cursors commit last."""
    c = coordinator
    if "recorder" not in c.hass.data:
        return {"available": False, "hours": 0}
    now = datetime.now(UTC).timestamp()
    end = int(now // 3600) * 3600
    cursors = c.state.setdefault("statistics", {})
    start = 0 if full else max(0, cursors.get(device_id, 0) - 7200)
    rows = await c.history.statistics(device_id, start, end)
    series = {}
    for row in rows:
        metric = row["metric"]
        if metric not in METRICS:
            continue
        series.setdefault(metric, []).append(
            {"start": datetime.fromtimestamp(row["ts"], UTC), "mean": row["mean"], "min": row["min"], "max": row["max"]}
        )
    for metric, statistics in series.items():
        unit, unit_class = METRICS[metric]
        async_add_external_statistics(
            c.hass,
            {
                "source": DOMAIN,
                "statistic_id": f"{DOMAIN}:{slugify(device_id)}_{metric.lower()}",
                "name": f"Sensibo · {(c.data[device_id].get('room') or {}).get('name', device_id)} · {metric}",
                "unit_of_measurement": unit,
                "unit_class": unit_class,
                "mean_type": StatisticMeanType.ARITHMETIC,
                "has_sum": False,
            },
            statistics,
        )
    await get_instance(c.hass).async_block_till_done()
    cursors[device_id] = end
    await c.save()
    return {"available": True, "hours": sum(len(values) for values in series.values()), "series": len(series)}
