"""Automation services, with compatible parameter names for existing Sensibo actions."""

import probatio as vol
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .websocket import allowed, dispatch


def async_register(hass):
    async def handler(call):
        data = dict(call.data)
        entity_ids = data.pop("entity_id", [])
        if isinstance(entity_ids, str):
            entity_ids = [entity_ids]
        registry = er.async_get(hass)
        selected = []
        for coordinator in hass.data.get(DOMAIN, {}).values():
            if data.get("entry_id") not in {None, coordinator.entry.entry_id}:
                continue
            for device_id in coordinator.data:
                if data.get("device_id") == device_id or any(
                    (item := registry.async_get(e))
                    and item.config_entry_id == coordinator.entry.entry_id
                    and item.unique_id == device_id
                    for e in entity_ids
                ):
                    selected.append((coordinator, device_id))
        if len(selected) != 1:
            raise HomeAssistantError("Select one Sensibo Extended climate entity or cloud device ID")
        coordinator, device_id = selected[0]
        user = await hass.auth.async_get_user(call.context.user_id) if call.context.user_id else None
        if user and not allowed(hass, user, coordinator, device_id, True):
            raise HomeAssistantError("You cannot control this device")
        name = call.service
        if name in {"set_remote", "reset_filter", "configure_rule", "import_history"} and user and not user.is_admin:
            raise HomeAssistantError("Administrator access is required")
        data.pop("entry_id", None)
        data.pop("device_id", None)
        if name == "full_state":
            names = {
                "target_temperature": "targetTemperature",
                "fan_mode": "fanLevel",
                "swing_mode": "swing",
                "horizontal_swing_mode": "horizontalSwing",
            }
            state = {names.get(k, k): v for k, v in data.items()}
            if state.get("mode") == "off":
                state = {"on": False}
            else:
                state["mode"] = (
                    "fan"
                    if state.get("mode") == "fan_only"
                    else "auto"
                    if state.get("mode") == "heat_cool"
                    else state.get("mode")
                )
                if state.get("mode") is None:
                    state.pop("mode", None)
                state.setdefault("on", True)
            await coordinator.command(device_id, state)
            return None
        if name == "get_device_capabilities":
            return {
                "capabilities": (coordinator.data[device_id].get("remoteCapabilities") or {})
                .get("modes", {})
                .get(data.get("hvac_mode") or data.get("mode"), {})
            }
        operation = {
            "assume_state": "assume_state",
            "enable_timer": "timer",
            "enable_climate_react": "react",
            "reset_filter": "reset_filter",
            "configure_rule": "rule_save",
            "import_history": "import_history",
        }.get(name)
        if operation == "assume_state" and "state" in data:
            data = {"on": data["state"] == "on"}
        if operation == "react" and "high_temperature_threshold" in data:
            high = float(data["high_temperature_threshold"])
            low = float(data["low_temperature_threshold"])
            if data["high_temperature_state"].get("temperatureUnit") == "F":
                high, low = (high - 32) * 5 / 9, (low - 32) * 5 / 9
            data = {
                "enabled": True,
                "deviceUid": device_id,
                "highTemperatureState": data["high_temperature_state"],
                "highTemperatureThreshold": high,
                "lowTemperatureState": data["low_temperature_state"],
                "lowTemperatureThreshold": low,
                "type": "feelsLike" if data.get("smart_type") == "feelslike" else data.get("smart_type", "temperature"),
            }
        result = await dispatch(hass, coordinator, operation, device_id, data, call.context)
        return result if name in {"import_history", "configure_rule"} else None

    common = {vol.Optional("entity_id"): vol.Any(str, [str]), vol.Optional("device_id"): str, vol.Optional("entry_id"): str}
    for name in (
        "full_state",
        "assume_state",
        "enable_timer",
        "enable_climate_react",
        "reset_filter",
        "configure_rule",
        "import_history",
        "get_device_capabilities",
    ):
        hass.services.async_register(
            DOMAIN,
            name,
            handler,
            schema=vol.Schema(common, extra=vol.ALLOW_EXTRA),
            supports_response=SupportsResponse.ONLY
            if name == "get_device_capabilities"
            else SupportsResponse.OPTIONAL
            if name in {"import_history", "configure_rule"}
            else SupportsResponse.NONE,
        )
