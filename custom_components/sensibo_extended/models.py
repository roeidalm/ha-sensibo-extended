"""Capability checks and sanitized public device snapshots."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from .const import MEASUREMENT_KEYS

AC_STATE_KEYS = frozenset({"on", "mode", "targetTemperature", "temperatureUnit", "fanLevel", "swing", "horizontalSwing", "light"})


def operational_state(value: dict | None) -> dict:
    """Ignore server timestamps and metadata when identifying actual state changes."""
    if not isinstance(value, dict):
        return {}
    return {k: v for k, v in value.items() if k in AC_STATE_KEYS and isinstance(v, (bool, str, int, float))}


def timestamp(value: Any) -> float | None:
    if isinstance(value, dict):
        value = value.get("time")
    if isinstance(value, (float, int)):
        return value / 1000 if value > 1e11 else float(value)
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed.replace(tzinfo=parsed.tzinfo or UTC).timestamp()
        except ValueError:
            return None
    return None


def validate_state(device: dict, update: dict) -> dict:
    """Validate against the currently selected remote, including nonuniform temperatures."""
    if not update or set(update) - AC_STATE_KEYS:
        raise ValueError("Unsupported AC setting")
    if "on" in update and not isinstance(update["on"], bool):
        raise ValueError("Power must be true or false")
    current = device.get("acState") or {}
    modes = (device.get("remoteCapabilities") or {}).get("modes") or {}
    mode = update.get("mode", current.get("mode"))
    if "mode" in update and mode not in modes:
        raise ValueError("This mode is not supported by the selected remote")
    capabilities = modes.get(mode, {})
    for key, cap in (("fanLevel", "fanLevels"), ("swing", "swing"), ("horizontalSwing", "horizontalSwing"), ("light", "light")):
        if key in update:
            values = capabilities.get(cap, [])
            canonical = next((v for v in values if str(v).lower() == str(update[key]).lower()), None)
            if canonical is None:
                raise ValueError(f"Unsupported {key} setting")
            update = {**update, key: canonical}
    if "targetTemperature" in update:
        unit = update.get("temperatureUnit", current.get("temperatureUnit", device.get("temperatureUnit", "C")))
        values = capabilities.get("temperatures", {}).get(unit, {}).get("values", [])
        if update["targetTemperature"] not in values:
            raise ValueError("Temperature is outside the remote's supported values")
    if "temperatureUnit" in update and update["temperatureUnit"] not in ("C", "F"):
        raise ValueError("Temperature unit must be C or F")
    return dict(update)


def public_device(device: dict, local: dict | None = None) -> dict:
    """Allowlist, rather than hoping all newly introduced private fields get redacted."""
    clean = device.get("filtersCleaning") or {}
    seconds = clean.get("acOnSecondsSinceLastFiltersClean")
    threshold = clean.get("filtersCleanSecondsThreshold")
    result = {
        "id": device["id"],
        "name": (device.get("room") or {}).get("name", "Sensibo"),
        "model": device.get("productModel"),
        "online": bool((device.get("connectionStatus") or {}).get("isAlive")),
        "firmware": device.get("firmwareVersion"),
        "available_firmware": device.get("currentlyAvailableFirmwareVersion"),
        "ac_state": operational_state(device.get("acState")),
        "capabilities": device.get("remoteCapabilities") or {},
        "remote_flavor": device.get("remoteFlavor"),
        "measurements": {k: (device.get("measurements") or {}).get(k) for k in MEASUREMENT_KEYS},
        "measurement_time": timestamp((device.get("measurements") or {}).get("time")),
        "filter": {
            "source": "sensibo",
            "required": clean.get("shouldCleanFilters"),
            "hours": seconds / 3600 if seconds is not None else None,
            "threshold_hours": threshold / 3600 if threshold else None,
            "percent": round(100 * seconds / threshold, 1) if threshold and seconds is not None else None,
            "last_cleaned": timestamp(clean.get("lastFiltersCleanTime")),
        },
        "timer": device.get("timer"),
        "schedules": device.get("schedules") or [],
        "cloud_react": device.get("smartMode"),
        "features": device.get("features") or [],
        "local": local or {},
    }
    return result
