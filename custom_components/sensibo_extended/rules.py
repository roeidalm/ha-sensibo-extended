"""Deterministic, persistent local rules. Decisions are independent of HA and cloud transport."""

from __future__ import annotations

import math
import uuid
from datetime import datetime

KINDS = {"schedule", "threshold", "auto_off", "presence", "window", "anti_mold"}


def validate_rule(rule: dict, devices: dict) -> dict:
    result = dict(rule)
    if result.get("kind") not in KINDS or result.get("device_id") not in devices:
        raise ValueError("Choose a supported rule and an existing device")
    result["id"] = str(result.get("id") or uuid.uuid4().hex)
    result["name"] = str(result.get("name") or result["kind"])[:100]
    result["enabled"] = bool(result.get("enabled", True))
    if result["kind"] in {"auto_off", "anti_mold"}:
        duration = float(result.get("minutes", 30 if result["kind"] == "auto_off" else 10))
        if not math.isfinite(duration) or not 1 <= duration <= 1440:
            raise ValueError("Duration must be between 1 and 1440 minutes")
        result["minutes"] = duration
    if result["kind"] == "schedule":
        try:
            hour, minute = map(int, result.get("time", "").split(":"))
            if not 0 <= hour <= 23 or not 0 <= minute <= 59:
                raise ValueError
        except (ValueError, AttributeError) as error:
            raise ValueError("Choose a valid local time") from error
        result["time"] = f"{hour:02}:{minute:02}"
        days = result.get("weekdays", list(range(7)))
        if not isinstance(days, list) or not days or any(type(d) is not int or d not in range(7) for d in days):
            raise ValueError("Choose at least one weekday")
        result["weekdays"] = days
    if result["kind"] == "threshold":
        if result.get("metric") not in {"temperature", "humidity", "feelsLike", "co2", "tvoc", "pm25"}:
            raise ValueError("Choose a supported measurement")
        low, high = float(result.get("low", 20)), float(result.get("high", 26))
        if not math.isfinite(low) or not math.isfinite(high) or low >= high:
            raise ValueError("The lower threshold must be below the upper threshold")
        result.update(low=low, high=high)
    if result["kind"] in {"presence", "window"}:
        entity = result.get("entity_id", "")
        if not isinstance(entity, str) or not entity.startswith(
            ("binary_sensor.", "person.", "device_tracker.", "input_boolean.")
        ):
            raise ValueError("Choose a presence or window entity")
    from .models import validate_state

    device = devices[result["device_id"]]
    for field in ("state", "low_state", "high_state"):
        if field in result:
            validate_state(device, result[field])
    if result["kind"] == "anti_mold" and "fan" not in (device.get("remoteCapabilities") or {}).get("modes", {}):
        raise ValueError("This remote does not support fan-only mode")
    return result


class RuleEngine:
    def __init__(self, state: dict | None = None) -> None:
        self.state = state or {}
        self.state.setdefault("rules", [])
        self.state.setdefault("memory", {})
        self.state.setdefault("pending", {})
        self.state.setdefault("generation", {})
        self.previous: dict[str, dict] = {}

    def save(self, rule: dict, devices: dict) -> dict:
        rule = validate_rule(rule, devices)
        self.state["rules"] = [r for r in self.state["rules"] if r["id"] != rule["id"]] + [rule]
        self.state["memory"].pop(rule["id"], None)
        self.state["pending"].pop(rule["id"], None)
        return rule

    def delete(self, rule_id: str) -> None:
        self.state["rules"] = [r for r in self.state["rules"] if r["id"] != rule_id]
        self.state["memory"].pop(rule_id, None)
        self.state["pending"].pop(rule_id, None)

    def manual(self, device_id: str) -> None:
        self.state["generation"][device_id] = self.state["generation"].get(device_id, 0) + 1
        self.state["pending"] = {k: v for k, v in self.state["pending"].items() if v["device_id"] != device_id}

    def tick(self, devices: dict, external: dict, local_now: datetime, now: float) -> list[dict]:
        """Return once-only commands. Persist state before sending to avoid replay on restart."""
        commands = []
        active = {r["id"] for r in self.state["rules"] if r["enabled"]}
        for key, pending in list(self.state["pending"].items()):
            if key not in active:
                self.state["pending"].pop(key)
                continue
            device = devices.get(pending["device_id"], {})
            if pending["at"] <= now and self._fresh(device, now):
                self.state["pending"].pop(key)
                if pending["generation"] == self.state["generation"].get(pending["device_id"], 0):
                    commands.append({**pending, "rule_id": key})
        for rule in self.state["rules"]:
            device_id, rule_id = rule["device_id"], rule["id"]
            device = devices.get(device_id, {})
            if not rule["enabled"] or not self._fresh(device, now):
                continue
            current = device.get("acState") or {}
            previous = self.previous.get(device_id)
            memory = self.state["memory"].setdefault(rule_id, {})
            kind = rule["kind"]
            state = None
            if kind == "schedule":
                occurrence = local_now.strftime("%Y-%m-%d") + "T" + rule["time"]
                if (
                    local_now.weekday() in rule["weekdays"]
                    and local_now.strftime("%H:%M") == rule["time"]
                    and memory.get("occurrence") != occurrence
                ):
                    memory["occurrence"] = occurrence
                    state = rule.get("state", {"on": True})
            elif kind == "threshold":
                value = (device.get("measurements") or {}).get(rule["metric"])
                if isinstance(value, (float, int)) and math.isfinite(value):
                    zone = "low" if value <= rule["low"] else "high" if value >= rule["high"] else memory.get("zone")
                    if zone and zone != memory.get("zone"):
                        memory["zone"] = zone
                        state = rule.get(zone + "_state", {"on": zone == "high"})
            elif kind in {"presence", "window"}:
                raw = external.get(rule["entity_id"])
                if raw not in {None, "unknown", "unavailable"}:
                    condition = raw in {"on", "home", "open"}
                    if memory.get("condition") != condition:
                        memory["condition"] = condition
                        if kind == "window":
                            state = {"on": False} if condition else rule.get("closed_state")
                        else:
                            state = rule.get("state", {"on": True}) if condition else {"on": False}
            elif kind == "auto_off":
                if (
                    current.get("on")
                    and (not memory.get("initialized") or (previous is not None and not previous.get("on")))
                    and rule_id not in self.state["pending"]
                ):
                    self._pending(rule, now, {"on": False})
                memory["initialized"] = True
            elif kind == "anti_mold":
                if previous and previous.get("on") and previous.get("mode") == "cool" and not current.get("on"):
                    state = {"on": True, "mode": "fan"}
                    self._pending(rule, now, {"on": False})
            if state is not None and any(current.get(k) != v for k, v in state.items()):
                commands.append(
                    {
                        "device_id": device_id,
                        "state": state,
                        "rule_id": rule_id,
                        "generation": self.state["generation"].get(device_id, 0),
                    }
                )
        blocked = {
            r["device_id"]
            for r in self.state["rules"]
            if r["enabled"] and r["kind"] == "window" and external.get(r["entity_id"]) in {"on", "open"}
        }
        grouped = {}
        for command in commands:
            device_id = command["device_id"]
            if device_id in blocked and command["state"].get("on") is True:
                continue
            prior = grouped.get(device_id)
            if prior is None or command["state"].get("on") is False:
                grouped[device_id] = command
        self.previous = {d: dict(p.get("acState") or {}) for d, p in devices.items()}
        return list(grouped.values())

    def _pending(self, rule: dict, now: float, state: dict) -> None:
        self.state["pending"][rule["id"]] = {
            "device_id": rule["device_id"],
            "at": now + rule["minutes"] * 60,
            "state": state,
            "generation": self.state["generation"].get(rule["device_id"], 0),
        }

    @staticmethod
    def _fresh(device: dict, now: float) -> bool:
        from .models import timestamp

        measured = timestamp((device.get("measurements") or {}).get("time"))
        return (
            bool((device.get("connectionStatus") or {}).get("isAlive")) and measured is not None and -300 <= now - measured <= 300
        )
