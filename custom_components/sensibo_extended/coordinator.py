"""Account coordinator, stream lifecycle, counters and persistent local rules."""

from __future__ import annotations

import asyncio
import logging
import random
import time
from contextlib import suppress
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .alerts import AlertManager
from .api import AuthenticationError, SensiboClient, SensiboError
from .backfill import import_history as run_import
from .const import DOMAIN, MEASUREMENT_KEYS
from .history import HistoryStore
from .models import operational_state, public_device, timestamp, validate_state
from .remote import remote_action
from .rules import RuleEngine
from .statistics import publish_statistics

LOGGER = logging.getLogger(__name__)


class SensiboCoordinator(DataUpdateCoordinator[dict]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: SensiboClient) -> None:
        super().__init__(hass, LOGGER, config_entry=entry, name=DOMAIN, update_interval=timedelta(seconds=60))
        self.entry = entry
        self.client = client
        self.stream_connected = False
        self._stream_task = None
        self._remote_task = None
        self._maintenance_task = None
        self.alerts = AlertManager(self)
        self._last_full = 0.0
        self._last_tick = time.time()
        self._locks: dict[str, asyncio.Lock] = {}
        self._expected: dict[str, dict] = {}
        self._tick_lock = asyncio.Lock()
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.state = {"devices": {}, "rules": {}}
        self.rules = RuleEngine()
        self.history = HistoryStore(
            hass.config.path(f"{DOMAIN}/{entry.entry_id}.sqlite3"), entry.options.get("retention_days", 365)
        )
        self.import_status: dict = {}
        self.remote_transactions: dict = {}

    async def initialize(self) -> None:
        self.state = await self.store.async_load() or {"devices": {}, "rules": {}}
        self.rules = RuleEngine(self.state.setdefault("rules", {}))
        self.remote_transactions = self.state.setdefault("remote_transactions", {})
        for transaction in self.remote_transactions.values():
            if transaction.get("detection", {}).get("state") == "starting":
                transaction["detection"]["state"] = "uncertain"
            if transaction.get("manual", {}).get("stage") in {"applying", "testing", "restoring"}:
                transaction["manual"]["stage"] = "uncertain"
        self.import_status = self.state.get("history_import", {})
        self.import_status["running"] = False
        await self.history.initialize()

    async def _async_update_data(self) -> dict:
        if self.stream_connected and time.monotonic() - self._last_full < 900 and self.data is not None:
            return self.data
        try:
            result = {p["id"]: p for p in await self.client.devices()}
            self.state["auth_failed"] = False
            await self.ingest(result)
            self._last_full = time.monotonic()
            return result
        except AuthenticationError as error:
            await self.alerts.check(auth_failed=True)
            raise ConfigEntryAuthFailed(str(error)) from error
        except SensiboError as error:
            raise UpdateFailed(str(error)) from error

    async def ingest(self, devices: dict) -> None:
        previous = self.data or {}
        for device_id, device in devices.items():
            old_firmware = (previous.get(device_id) or {}).get("firmwareVersion")
            if old_firmware and device.get("firmwareVersion") and old_firmware != device["firmwareVersion"]:
                await self.history.add_event(
                    device_id, "firmware_changed", "sensibo", {"previous": old_firmware, "installed": device["firmwareVersion"]}
                )
            current = operational_state(device.get("acState"))
            old = operational_state((previous.get(device_id) or {}).get("acState"))
            if old and current and current != old:
                expected = self._expected.get(device_id)
                if (
                    expected
                    and all(current.get(k) == v for k, v in expected["state"].items())
                    and expected["until"] >= time.time()
                ):
                    self._expected.pop(device_id, None)
                else:
                    self.rules.manual(device_id)
                    await self.history.add_event(device_id, "state_changed", "external", {"acState": current})
            measurements = device.get("measurements") or {}
            ts = timestamp(measurements.get("time"))
            if ts is not None:
                await self.history.add_measurements(
                    device_id, [(k, ts, measurements[k], "sensibo") for k in MEASUREMENT_KEYS if measurements.get(k) is not None]
                )
        self.state["rules"] = self.rules.state
        self.store.async_delay_save(lambda: self.state, 10)

    async def start(self) -> None:
        self._stream_task = self.entry.async_create_background_task(self.hass, self._stream_loop(), f"{DOMAIN} SSE")
        self._remote_task = self.entry.async_create_background_task(
            self.hass, self._remote_loop(), f"{DOMAIN} remote recognition"
        )
        self.entry.async_on_unload(async_track_time_interval(self.hass, self._tick, timedelta(seconds=30)))
        self._listen_external()
        self._maintenance_task = self.entry.async_create_background_task(
            self.hass, self._maintenance_loop(), f"{DOMAIN} history and statistics"
        )

    async def _maintenance_loop(self) -> None:
        while True:
            try:
                await self.import_history(1, full=self.state.get("history_resume_full", False))
                for _ in range(12):
                    for device_id in list(self.data or {}):
                        await publish_statistics(self, device_id)
                    await self.history.prune()
                    await asyncio.sleep(3600)
            except AuthenticationError:
                await self.alerts.check(auth_failed=True)
                self.entry.async_start_reauth(self.hass)
                return
            except SensiboError, HomeAssistantError, OSError, ValueError:
                self.import_status.update(running=False, error="Local history maintenance failed; the archive is retained")
                await self.save()
                await asyncio.sleep(900)

    async def _remote_loop(self) -> None:
        """Resume pending recognition after restart, including delayed cancellation."""
        while True:
            for device_id, transaction in tuple(self.remote_transactions.items()):
                detection = transaction.get("detection") or transaction.get("manual") or {}
                if device_id not in (self.data or {}) or time.time() < detection.get("next_poll", 0):
                    continue
                operation = "remote_detect_poll"
                if transaction.get("manual"):
                    if time.time() < transaction["expires"]:
                        continue
                    operation = "remote_cancel"
                elif not transaction.get("recognition_id"):
                    if not detection or transaction.get("cancel_requested") or time.time() < transaction["expires"]:
                        continue
                    operation = "remote_cancel"
                elif (
                    not transaction.get("cancel_requested")
                    and (detection.get("state") == "found" or detection.get("is_running") is False)
                    and time.time() < transaction["expires"]
                ):
                    continue
                try:
                    await remote_action(self, operation, device_id, {})
                except AuthenticationError:
                    self.entry.async_start_reauth(self.hass)
                    return
                except SensiboError, ValueError, OSError, TimeoutError:
                    # Keep the session/original profile: a failed read is not a
                    # stopped session and must never enable a duplicate start.
                    detection["error"] = "Recognition status is unavailable. Recovery has been retained"
                    detection["next_poll"] = time.time() + max(5, getattr(self.client, "retry_at", 0) - time.monotonic())
                    await self.save()
                self.async_update_listeners()
            await asyncio.sleep(1)

    def _listen_external(self) -> None:
        if remove := getattr(self, "_external_remove", None):
            remove()
        entity_ids = {r["entity_id"] for r in self.rules.state["rules"] if r.get("entity_id")}
        entity_ids.update(s["power_entity"] for s in self.state["devices"].values() if s.get("power_entity"))
        self._external_remove = async_track_state_change_event(self.hass, list(entity_ids), self._tick) if entity_ids else None

    async def _stream_loop(self) -> None:
        delay = 2.0
        while True:
            try:
                async for event, payload in self.client.stream():
                    if event == "resync":
                        break
                    if event == "hello":
                        self.stream_connected = True
                        self._last_full = 0
                        await self.async_refresh()
                        delay = 2
                    elif event == "measurements" and payload.get("id") in (self.data or {}):
                        devices = dict(self.data)
                        device = dict(devices[payload["id"]])
                        device["measurements"] = {**(device.get("measurements") or {}), **payload.get("measurements", {})}
                        devices[payload["id"]] = device
                        await self.ingest(devices)
                        self.async_set_updated_data(devices)
                    elif event == "changed" and payload.get("id") in (self.data or {}):
                        devices = dict(self.data)
                        devices[payload["id"]] = await self.client.device(payload["id"])
                        await self.ingest(devices)
                        self.async_set_updated_data(devices)
                    elif event == "changed" and payload.get("podId"):
                        self._last_full = 0
                        await self.async_request_refresh()
            except AuthenticationError:
                await self.alerts.check(auth_failed=True)
                self.entry.async_start_reauth(self.hass)
                return
            except SensiboError, OSError, TimeoutError, ValueError, aiohttp_error_types():
                pass
            finally:
                self.stream_connected = False
                self.async_update_listeners()
            await asyncio.sleep(max(delay + random.uniform(0, 1), self.client.retry_at - time.monotonic()))
            delay = min(delay * 2, 300)

    async def refresh_device(self, device_id: str) -> None:
        devices = dict(self.data)
        devices[device_id] = await self.client.device(device_id)
        await self.ingest(devices)
        self.async_set_updated_data(devices)

    async def command(
        self,
        device_id: str,
        state: dict,
        *,
        source: str = "manual",
        generation: int | None = None,
        actual_on: bool | None = None,
        manual_context: tuple[str, int] | None = None,
    ) -> None:
        async with self._locks.setdefault(device_id, asyncio.Lock()):
            if device_id not in self.data:
                raise HomeAssistantError("Device is no longer in this account")
            if source == "local_rule" and device_id in self.remote_transactions:
                return
            if generation is not None and generation != self.rules.state["generation"].get(device_id, 0):
                return
            try:
                if manual_context is not None:
                    transaction = self.remote_transactions.get(device_id, {})
                    manual = transaction.get("manual", {})
                    if (
                        source != "remote_test"
                        or (manual.get("id"), manual.get("index")) != manual_context
                        or manual.get("stage") != "testing"
                        or transaction.get("candidate") != self.data[device_id].get("remoteFlavor")
                    ):
                        raise ValueError("This remote test was cancelled or replaced. Refresh before continuing")
                state = validate_state(self.data[device_id], state)
                if actual_on is not None and (
                    source != "remote_test" or type(actual_on) is not bool or set(state) != {"on"} or state["on"] == actual_on
                ):
                    raise ValueError("Confirm the actual AC state and choose the opposite power state for the test")
                if source == "manual":
                    self.rules.manual(device_id)
                # Save cancellation/fired decisions before a network write.
                await self.save()
                if actual_on is not None and (self.data[device_id].get("acState") or {}).get("on") != actual_on:
                    # The user explicitly confirmed the physical state. Correct
                    # only the reported state before sending the observable test.
                    await self.client.assume_state(device_id, actual_on)
                    await self.history.add_event(device_id, "state_corrected", source, {"acState": {"on": actual_on}})
                self._expected[device_id] = {"state": state, "until": time.time() + 45}
                await self.client.set_state(device_id, state)
                await self.history.add_event(device_id, "command", source, {"acState": state})
                await self.refresh_device(device_id)
            except (SensiboError, ValueError) as error:
                await self.history.add_event(device_id, "command_failed", source, {"error": type(error).__name__})
                raise HomeAssistantError(str(error)) from error

    async def _tick(self, _event=None) -> None:
        if self._tick_lock.locked() or not self.data:
            return
        async with self._tick_lock:
            now = time.time()
            elapsed = min(max(0, now - self._last_tick), 90)
            self._last_tick = now
            external = {s.entity_id: s.state for s in self.hass.states.async_all()}
            for device_id, device in self.data.items():
                local = self.state["devices"].setdefault(device_id, {})
                if self.rules._fresh(device, now) and (device.get("acState") or {}).get("on"):
                    local["runtime_seconds"] = local.get("runtime_seconds", 0) + elapsed
                    local["filter_seconds"] = local.get("filter_seconds", 0) + elapsed
                    power = None
                    if entity_id := local.get("power_entity"):
                        entity = self.hass.states.get(entity_id)
                        if (
                            entity
                            and (now - entity.last_updated.timestamp()) <= 300
                            and entity.attributes.get("unit_of_measurement") in {"W", "kW"}
                        ):
                            with suppress(ValueError, TypeError):
                                power = float(entity.state) * (1000 if entity.attributes["unit_of_measurement"] == "kW" else 1)
                    elif local.get("rated_watts") is not None:
                        power = local["rated_watts"]
                    if power is not None and 0 <= power <= 100000:
                        energy_key = "measured_energy_kwh" if local.get("power_entity") else "energy_kwh"
                        local[energy_key] = local.get(energy_key, 0) + power * elapsed / 3600000
                derived = [("runtime_hours", now, local.get("runtime_seconds", 0) / 3600, "local")]
                for key in ("energy_kwh", "measured_energy_kwh"):
                    if key in local:
                        derived.append((key, now, local[key], "measured" if key == "measured_energy_kwh" else "estimated"))
                await self.history.add_measurements(device_id, derived)
            commands = (
                []
                if self.client.read_only or not self.last_update_success
                else self.rules.tick(self.data, external, dt_util.now(), now)
            )
            await self.save()
            for command in commands:
                try:
                    await self.command(
                        command["device_id"], command["state"], source="local_rule", generation=command.get("generation")
                    )
                    self.state.setdefault("rule_errors", {}).pop(command["rule_id"], None)
                except HomeAssistantError as error:
                    self.state.setdefault("rule_errors", {})[command["rule_id"]] = str(error)
                    await self.history.add_event(
                        command["device_id"], "rule_failed", "local_rule", {"rule_id": command["rule_id"], "error": str(error)}
                    )
            await self.alerts.check()
            self.async_update_listeners()

    async def save(self) -> None:
        self.state["rules"] = self.rules.state
        await self.store.async_save(self.state)

    def snapshot(self, allowed_ids: set[str] | None = None) -> dict:
        return {
            "entry_id": self.entry.entry_id,
            "read_only": self.client.read_only,
            "stream_connected": self.stream_connected,
            "devices": [
                public_device(p, self.state["devices"].get(d))
                for d, p in (self.data or {}).items()
                if allowed_ids is None or d in allowed_ids
            ],
            "rules": [r for r in self.rules.state["rules"] if allowed_ids is None or r["device_id"] in allowed_ids],
            "rule_errors": self.state.get("rule_errors", {}),
            "import": self.import_status,
            "full_import": self.state.get("history_full_import", {}),
            "alerts": {
                d: self.state.get("alerts", {}).get(d, {}).get("episodes", {})
                for d in (self.data or {})
                if allowed_ids is None or d in allowed_ids
            },
        }

    async def import_history(self, days: int = 1, device_id: str | None = None, *, full=False) -> dict:
        return await run_import(self, days, device_id, full=full)

    async def stop(self) -> None:
        if self._maintenance_task:
            self._maintenance_task.cancel()
            with suppress(asyncio.CancelledError):
                await self._maintenance_task
        if self._remote_task:
            self._remote_task.cancel()
            with suppress(asyncio.CancelledError):
                await self._remote_task
        if self._stream_task:
            self._stream_task.cancel()
            with suppress(asyncio.CancelledError):
                await self._stream_task
        if getattr(self, "_external_remove", None):
            self._external_remove()
        await self.save()


def aiohttp_error_types():
    from aiohttp import ClientError

    return ClientError
