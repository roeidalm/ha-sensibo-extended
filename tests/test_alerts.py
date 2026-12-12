"""Debouncing, restart deduplication and stale-data inference boundaries."""

import copy
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from homeassistant.exceptions import HomeAssistantError

from custom_components.sensibo_extended.alerts import AlertEngine, AlertManager


def test_episode_debounce_retry_and_restart():
    state = {}
    engine = AlertEngine(state)
    assert engine.transition("offline", True, 300, 1000) is None
    assert engine.transition("offline", True, 300, 1300) == "send"
    restored = AlertEngine(copy.deepcopy(state))
    assert restored.transition("offline", True, 300, 1400) is None
    assert restored.transition("offline", True, 300, 2200) == "send"
    restored.state["episodes"]["offline"]["delivered"] = True
    assert restored.transition("offline", True, 300, 10000) is None
    assert restored.transition("offline", False, 300, 10001) == "resolved"
    assert restored.transition("offline", True, 300, 10002) is None


def test_performance_requires_fresh_directional_evidence(device):
    device["acState"].update(on=True, mode="heat", targetTemperature=27)
    device["measurements"].update(temperature=20, time=10000)
    engine = AlertEngine({})
    assert engine.evaluate(device, {}, {}, 10000)["performance"] == (False, 0)
    device["measurements"]["time"] = 11800
    assert engine.evaluate(device, {}, {}, 11800)["performance"] == (True, 0)
    device["measurements"]["temperature"] = 20.5
    assert engine.evaluate(device, {}, {}, 11800)["performance"] == (False, 0)
    device["measurements"]["temperature"] = 20
    assert engine.evaluate(device, {}, {}, 13000)["performance"] == (False, 0)
    assert engine.evaluate(device, {}, {}, 13000)["stale"] == (True, 0)
    device["measurements"]["time"] = 13000
    assert engine.evaluate(device, {}, {}, 13000)["performance"] == (False, 0)


def test_fahrenheit_target_and_setup_suspend_inference(device):
    device["acState"].update(on=True, mode="cool", targetTemperature=68, temperatureUnit="F")
    device["measurements"].update(temperature=27, time=10000)
    engine = AlertEngine({})
    engine.evaluate(device, {}, {}, 10000)
    device["measurements"]["time"] = 11800
    assert engine.evaluate(device, {}, {}, 11800)["performance"][0]
    assert not engine.evaluate(device, {}, {}, 11800, suspended=True)["performance"][0]


def test_presence_and_window_need_current_valid_sensor(device):
    device["acState"]["on"] = True
    device["measurements"]["time"] = 10000
    settings = {"window_entity": "binary_sensor.window", "presence_entity": "person.owner"}
    external = {
        "binary_sensor.window": {"state": "on", "updated": 10000},
        "person.owner": {"state": "unavailable", "updated": 10000},
    }
    engine = AlertEngine({})
    assert engine.evaluate(device, settings, external, 10000)["window"] == (True, 300)
    assert not engine.evaluate(device, settings, external, 10000)["away"][0]
    external["binary_sensor.window"]["updated"] = 9000
    assert not engine.evaluate(device, settings, external, 10000)["window"][0]


async def test_failed_phone_delivery_keeps_ha_alert_and_retries_without_spam(device, monkeypatch):
    device["filtersCleaning"]["shouldCleanFilters"] = True
    create, dismiss = Mock(), Mock()
    monkeypatch.setattr("custom_components.sensibo_extended.alerts.persistent_notification.async_create", create)
    monkeypatch.setattr("custom_components.sensibo_extended.alerts.persistent_notification.async_dismiss", dismiss)
    c = SimpleNamespace(
        data={device["id"]: device},
        state={"devices": {device["id"]: {"alerts": {"notify_service": "mobile_app_owner"}}}},
        remote_transactions={},
        rules=SimpleNamespace(state={"rules": []}),
        import_status={},
        entry=SimpleNamespace(entry_id="test"),
        save=AsyncMock(),
        history=SimpleNamespace(add_event=AsyncMock()),
        hass=SimpleNamespace(states=SimpleNamespace(async_all=lambda: [])),
    )
    manager = AlertManager(c)
    manager.notify = AsyncMock(side_effect=HomeAssistantError("Phone unavailable"))
    await manager.check()
    await manager.check()
    assert create.call_count == 1
    manager.notify.assert_awaited_once()
    episode = c.state["alerts"][device["id"]]["episodes"]["filter"]
    assert episode["active"] and not episode["delivered"]
    device["filtersCleaning"]["shouldCleanFilters"] = False
    await manager.check()
    dismiss.assert_called_once()
