"""Persistent, debounced notifications. Alerts never issue appliance commands."""

from __future__ import annotations

import asyncio
import math
import time

from homeassistant.components import persistent_notification
from homeassistant.exceptions import HomeAssistantError

from .models import timestamp

KINDS = {
    "filter",
    "offline",
    "stale",
    "performance",
    "long_run",
    "humidity",
    "co2",
    "tvoc",
    "window",
    "away",
    "firmware",
    "rules",
    "history",
    "auth",
}
DEFAULTS = {
    "enabled": True,
    "notify_service": None,
    "language": "en",
    "performance_minutes": 30,
    "long_run_hours": 6,
    "humidity_limit": 70,
    "co2_limit": 1200,
    "tvoc_limit": 500,
    "window_entity": None,
    "presence_entity": None,
}
TEXT = {
    "filter": ("The AC filter cleaning interval has been reached.", "הגיע הזמן לנקות את מסנני המזגן."),
    "offline": ("Sensibo has been offline for at least 5 minutes.", "מכשיר Sensibo אינו מחובר כבר 5 דקות לפחות."),
    "stale": (
        "No fresh measurements for at least 10 minutes. Sensor-based rules are suspended.",
        "לא התקבלו מדידות עדכניות במשך 10 דקות לפחות. כללים התלויים במדידות מושהים.",
    ),
    "performance": (
        "The reported temperature is not moving towards the target. Check the AC response and doors/windows. This is an estimate, not a fault diagnosis.",
        "הטמפרטורה המדווחת אינה מתקדמת לכיוון היעד. כדאי לבדוק שהמזגן מגיב ושהחלונות סגורים. זו הערכה, לא אבחון תקלה.",
    ),
    "long_run": (
        "The AC has been reported on for the configured continuous run interval.",
        "המזגן מדווח כדולק ברציפות מעבר למשך שהוגדר.",
    ),
    "humidity": ("Humidity has been above the configured threshold for 30 minutes.", "הלחות מעל הסף שהוגדר כבר 30 דקות."),
    "co2": (
        "CO₂ has been above the configured threshold for 15 minutes. Consider ventilation.",
        "מדד CO₂ מעל הסף שהוגדר כבר 15 דקות. כדאי לשקול אוורור.",
    ),
    "tvoc": (
        "TVOC has been above the configured threshold for 15 minutes. Consider ventilation.",
        "מדד TVOC מעל הסף שהוגדר כבר 15 דקות. כדאי לשקול אוורור.",
    ),
    "window": ("The AC is reported on while the selected window is open.", "המזגן מדווח כדולק בזמן שהחלון שנבחר פתוח."),
    "away": (
        "The AC is reported on while the selected presence entity reports away.",
        "המזגן מדווח כדולק בזמן שחיישן הנוכחות שנבחר מדווח שאין נוכחות.",
    ),
    "firmware": (
        "Sensibo reports a different available firmware version. Updates remain managed by Sensibo.",
        "Sensibo מדווחת על גרסת קושחה זמינה שונה. העדכונים מנוהלים בידי Sensibo.",
    ),
    "rules": (
        "A local rule failed. Review the rule log in Sensibo Extended.",
        "כלל מקומי נכשל. יש לבדוק את יומן הכללים ב־Sensibo Extended.",
    ),
    "history": (
        "A history import failed. The existing local archive is retained.",
        "ייבוא היסטוריה נכשל. הארכיון המקומי הקיים נשמר.",
    ),
    "auth": ("Sign in to Sensibo again in the integration settings.", "נדרשת התחברות מחדש ל־Sensibo בהגדרות האינטגרציה."),
}


def finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


class AlertEngine:
    """Evaluate conditions with persisted episode state and no transport dependency."""

    def __init__(self, state: dict):
        self.state = state

    def evaluate(
        self, device: dict, settings: dict, external: dict, now: float, *, suspended=False
    ) -> dict[str, tuple[bool, float]]:
        options = {**DEFAULTS, **settings}
        m, ac = device.get("measurements") or {}, device.get("acState") or {}
        ts = timestamp(m.get("time"))
        fresh = ts is not None and -300 <= now - ts <= 300 and (device.get("connectionStatus") or {}).get("isAlive") is True
        on = ac.get("on") is True
        clean = device.get("filtersCleaning") or {}
        conditions = {
            "offline": ((device.get("connectionStatus") or {}).get("isAlive") is False, 300),
            "stale": (ts is None or now - ts > 600, 0),
            "filter": (clean.get("shouldCleanFilters") is True, 0),
            "firmware": (
                bool(
                    device.get("firmwareVersion")
                    and device.get("currentlyAvailableFirmwareVersion")
                    and device["firmwareVersion"] != device["currentlyAvailableFirmwareVersion"]
                ),
                0,
            ),
        }
        if not clean and finite(settings.get("filter_hours")) and settings["filter_hours"] > 0:
            conditions["filter"] = (settings.get("filter_seconds", 0) >= settings["filter_hours"] * 3600, 0)
        for kind, delay in (("humidity", 1800), ("co2", 900), ("tvoc", 900)):
            conditions[kind] = (fresh and finite(m.get(kind)) and m[kind] > options[kind + "_limit"], delay)
        signature = [on, ac.get("mode"), ac.get("targetTemperature"), ac.get("temperatureUnit")]
        run = self.state.setdefault("run", {})
        # Data gaps and setup activity invalidate the inference, rather than counting as failure.
        if not fresh or suspended or not on:
            run.clear()
        elif run.get("signature") != signature:
            run.setdefault("on_since", now)
            run.update(signature=signature, since=now, baseline=m.get("temperature"))
        temperature, baseline, target = m.get("temperature"), run.get("baseline"), ac.get("targetTemperature")
        if finite(target) and ac.get("temperatureUnit") == "F":
            target = (target - 32) * 5 / 9
        performance = False
        if (
            fresh
            and not suspended
            and on
            and all(finite(v) for v in (temperature, baseline, target))
            and now - run.get("since", now) >= options["performance_minutes"] * 60
        ):
            direction = 1 if ac.get("mode") == "heat" else -1 if ac.get("mode") == "cool" else 0
            performance = bool(
                direction
                and (target - baseline) * direction >= 2
                and (target - temperature) * direction >= 2
                and (temperature - baseline) * direction < 0.3
            )
        conditions["performance"] = (performance, 0)
        conditions["long_run"] = (
            fresh and on and not suspended and now - run.get("on_since", now) >= options["long_run_hours"] * 3600,
            0,
        )
        for kind, field, active in (
            ("window", "window_entity", {"on", "open"}),
            ("away", "presence_entity", {"off", "not_home"}),
        ):
            entity = external.get(options.get(field))
            valid = entity and now - entity["updated"] <= 300
            conditions[kind] = (bool(fresh and on and valid and entity["state"] in active), 300)
        return conditions

    def transition(self, kind, active, delay, now):
        record = self.state.setdefault("episodes", {}).setdefault(kind, {})
        if not active:
            was_active = record.get("active", False)
            record.clear()
            return "resolved" if was_active else None
        record.setdefault("since", now)
        if now - record["since"] < delay:
            return None
        record["active"] = True
        if record.get("delivered") or now - record.get("attempted", -1e12) < 900:
            return None
        record["attempted"] = now
        return "send"


class AlertManager:
    def __init__(self, coordinator):
        self.coordinator = coordinator
        self._lock = asyncio.Lock()

    async def check(self, auth_failed=None):
        async with self._lock:
            await self._check(auth_failed)

    async def _check(self, auth_failed):
        c, now = self.coordinator, time.time()
        if auth_failed is not None:
            c.state["auth_failed"] = auth_failed
        auth_failed = c.state.get("auth_failed", False)
        external = {s.entity_id: {"state": s.state, "updated": s.last_updated.timestamp()} for s in c.hass.states.async_all()}
        for device_id, device in (c.data or {}).items():
            local = c.state["devices"].setdefault(device_id, {})
            options = {**DEFAULTS, **local.get("alerts", {})}
            state = c.state.setdefault("alerts", {}).setdefault(device_id, {})
            engine = AlertEngine(state)
            conditions = engine.evaluate(
                device, {**local, **options}, external, now, suspended=device_id in c.remote_transactions
            )
            conditions["auth"] = (auth_failed, 0)
            conditions["rules"] = (
                any(
                    r["id"] in c.state.get("rule_errors", {})
                    for r in c.rules.state["rules"]
                    if r["device_id"] == device_id and r["enabled"]
                ),
                0,
            )
            conditions["history"] = (bool(c.import_status.get("error")), 0)
            for kind, (active, delay) in conditions.items():
                transition = engine.transition(kind, bool(active and options["enabled"]), delay, now)
                notification_id = f"sensibo_extended_{c.entry.entry_id}_{device_id}_{kind}"
                if transition == "resolved":
                    persistent_notification.async_dismiss(c.hass, notification_id)
                    await c.history.add_event(device_id, "alert_resolved", "local", {"kind": kind})
                elif transition == "send":
                    # Persist the attempt before delivery. Restarts never spam the phone.
                    await c.save()
                    language = options["language"] == "he"
                    title = f"Sensibo · {(device.get('room') or {}).get('name', 'AC')}"
                    message = TEXT[kind][int(language)]
                    persistent_notification.async_create(c.hass, message, title, notification_id)
                    error = None
                    if target := options["notify_service"]:
                        try:
                            await self.notify(target, title, message, notification_id)
                        except HomeAssistantError:
                            error = "notification_delivery_failed"
                    record = state["episodes"][kind]
                    record["delivered"] = error is None
                    record["delivery_error"] = error
                    await c.history.add_event(
                        device_id, "alert", "local", {"kind": kind, "mobile_requested": bool(target), "delivery_error": error}
                    )
            await c.save()

    async def notify(self, target, title, message, tag):
        hass = self.coordinator.hass
        if not target.startswith("mobile_app_") or not hass.services.has_service("notify", target):
            raise HomeAssistantError("Choose an available Companion App notification action")
        await hass.services.async_call(
            "notify",
            target,
            {"title": title, "message": message, "data": {"tag": tag, "url": "/sensibo-extended"}},
            blocking=True,
        )
