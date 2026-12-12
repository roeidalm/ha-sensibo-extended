"""Behavior across overrides, stale readings, restarts and DST."""

import copy
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest

from custom_components.sensibo_extended.models import validate_state
from custom_components.sensibo_extended.rules import RuleEngine


def tick(engine, device, now=None, external=None):
    now = now or datetime.now(UTC)
    device["measurements"]["time"] = {"time": now.timestamp()}
    return engine.tick({device["id"]: device}, external or {}, now, now.timestamp())


def test_threshold_hysteresis_no_repeat_and_freshness(device):
    engine = RuleEngine()
    engine.save(
        {"kind": "threshold", "device_id": device["id"], "metric": "temperature", "low": 20, "high": 26}, {device["id"]: device}
    )
    device["measurements"]["temperature"] = 30
    assert len(tick(engine, device)) == 1
    assert not tick(engine, device)
    device["measurements"]["temperature"] = 23
    assert not tick(engine, device)
    device["acState"]["on"] = True
    device["measurements"]["temperature"] = 18
    assert tick(engine, device)[0]["state"] == {"on": False}
    device["measurements"]["time"] = {"time": 0}
    assert not engine.tick({device["id"]: device}, {}, datetime.now(UTC), datetime.now(UTC).timestamp())


def test_manual_change_cancels_pending_even_after_restart(device):
    engine = RuleEngine()
    engine.save({"kind": "auto_off", "device_id": device["id"], "minutes": 1}, {device["id"]: device})
    device["acState"]["on"] = True
    now = datetime.now(UTC)
    tick(engine, device, now)
    assert engine.state["pending"]
    restored = RuleEngine(copy.deepcopy(engine.state))
    restored.manual(device["id"])
    assert not restored.state["pending"]
    device["acState"]["on"] = False
    assert not tick(restored, device, datetime.fromtimestamp(now.timestamp() + 70, UTC))


def test_due_timer_survives_restart_but_only_fires_once(device):
    engine = RuleEngine()
    engine.save({"kind": "auto_off", "device_id": device["id"], "minutes": 1}, {device["id"]: device})
    device["acState"]["on"] = True
    now = datetime.now(UTC)
    tick(engine, device, now)
    restored = RuleEngine(copy.deepcopy(engine.state))
    commands = tick(restored, device, datetime.fromtimestamp(now.timestamp() + 70, UTC))
    assert len(commands) == 1 and commands[0]["state"] == {"on": False}
    assert not tick(restored, device, datetime.fromtimestamp(now.timestamp() + 71, UTC))


def test_schedule_does_not_repeat_in_fall_dst_hour(device):
    engine = RuleEngine()
    zone = ZoneInfo("Europe/Berlin")
    day = datetime(2026, 10, 25, 2, 30, tzinfo=zone, fold=0)
    engine.save({"kind": "schedule", "device_id": device["id"], "time": "02:30", "weekdays": [6]}, {device["id"]: device})
    assert len(tick(engine, device, day)) == 1
    restored = RuleEngine(copy.deepcopy(engine.state))
    assert not tick(restored, device, day.replace(fold=1))


def test_window_unknown_and_overrides_do_not_fight(device):
    device["acState"]["on"] = True
    engine = RuleEngine()
    engine.save({"kind": "window", "device_id": device["id"], "entity_id": "binary_sensor.study_window"}, {device["id"]: device})
    assert not tick(engine, device, external={"binary_sensor.study_window": "unavailable"})
    assert tick(engine, device, external={"binary_sensor.study_window": "on"})[0]["state"] == {"on": False}
    engine.manual(device["id"])
    assert not tick(engine, device, external={"binary_sensor.study_window": "on"})


@pytest.mark.parametrize(
    "state", [{"mode": "invalid"}, {"targetTemperature": 200}, {"fanLevel": "unsupported"}, {"on": "false"}, {"unknown": True}]
)
def test_reject_state_outside_remote_capabilities(device, state):
    with pytest.raises(ValueError):
        validate_state(device, state)


def test_remote_capability_changes_take_effect_immediately(device):
    validate_state(device, {"targetTemperature": 24})
    device["remoteCapabilities"]["modes"]["cool"]["temperatures"]["C"]["values"] = [18, 20, 22]
    with pytest.raises(ValueError):
        validate_state(device, {"targetTemperature": 24})


def test_open_window_prevents_conflicting_threshold_turn_on(device):
    engine = RuleEngine()
    for rule in [
        {"kind": "window", "device_id": device["id"], "entity_id": "binary_sensor.study_window"},
        {"kind": "threshold", "device_id": device["id"], "metric": "temperature", "low": 20, "high": 26},
    ]:
        engine.save(rule, {device["id"]: device})
    device["measurements"]["temperature"] = 30
    assert not tick(engine, device, external={"binary_sensor.study_window": "on"})


def test_legacy_case_insensitive_swing_values_are_mapped(device):
    assert validate_state(device, {"swing": "rangefull"})["swing"] == "rangeFull"


def test_new_auto_off_arms_when_device_is_already_running_without_replay(device):
    engine = RuleEngine()
    device["acState"]["on"] = True
    now = datetime.now(UTC)
    tick(engine, device, now)  # Device was already running before this rule existed.
    rule = engine.save({"kind": "auto_off", "device_id": device["id"], "minutes": 1}, {device["id"]: device})
    tick(engine, device, now)
    assert rule["id"] in engine.state["pending"]
    commands = tick(engine, device, datetime.fromtimestamp(now.timestamp() + 61, UTC))
    assert len(commands) == 1 and commands[0]["state"] == {"on": False}
    # A failed/uncertain write must not schedule a duplicate off every minute.
    assert not tick(engine, device, datetime.fromtimestamp(now.timestamp() + 130, UTC))
    restored = RuleEngine(copy.deepcopy(engine.state))
    assert not tick(restored, device, datetime.fromtimestamp(now.timestamp() + 200, UTC))
    assert not restored.state["pending"]
