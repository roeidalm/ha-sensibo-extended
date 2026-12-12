"""Only actual control-state changes cancel a pending local sequence."""

import asyncio
import copy
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.sensibo_extended.api import SensiboError
from custom_components.sensibo_extended.coordinator import SensiboCoordinator
from custom_components.sensibo_extended.rules import RuleEngine


async def test_server_timestamp_update_does_not_count_as_manual_override(device):
    device["acState"]["timestamp"] = {"time": 1700000000, "secondsAgo": 30}
    engine = RuleEngine()
    engine.manual = Mock(wraps=engine.manual)
    coordinator = SimpleNamespace(
        data={device["id"]: copy.deepcopy(device)},
        _expected={},
        rules=engine,
        history=SimpleNamespace(add_event=AsyncMock(), add_measurements=AsyncMock()),
        state={},
        store=SimpleNamespace(async_delay_save=Mock()),
    )
    device["acState"]["timestamp"]["secondsAgo"] = 60
    await SensiboCoordinator.ingest(coordinator, {device["id"]: device})
    engine.manual.assert_not_called()
    coordinator.history.add_event.assert_not_awaited()
    device["acState"]["fanLevel"] = "low"
    await SensiboCoordinator.ingest(coordinator, {device["id"]: device})
    engine.manual.assert_called_once_with(device["id"])
    assert "timestamp" not in coordinator.history.add_event.call_args.args[3]["acState"]


async def test_local_rule_cannot_send_commands_during_remote_setup(device):
    coordinator = SimpleNamespace(
        _locks={},
        data={device["id"]: device},
        remote_transactions={device["id"]: {"original": "Example Profile"}},
        client=SimpleNamespace(set_state=AsyncMock()),
        save=AsyncMock(),
    )
    await SensiboCoordinator.command(coordinator, device["id"], {"on": True}, source="local_rule")
    coordinator.client.set_state.assert_not_awaited()
    coordinator.save.assert_not_awaited()


async def test_uncertain_start_recovery_honors_retry_backoff(device, monkeypatch):
    clock = [1000]
    transaction = {"expires": 900, "detection": {"state": "uncertain"}}
    coordinator = SimpleNamespace(
        data={device["id"]: device},
        remote_transactions={device["id"]: transaction},
        client=SimpleNamespace(retry_at=0),
        save=AsyncMock(),
        async_update_listeners=Mock(),
    )
    recover = AsyncMock(side_effect=SensiboError("Recovery retained"))

    async def tick(seconds):
        assert seconds == 1
        clock[0] += 1
        if clock[0] >= 1004:
            raise asyncio.CancelledError

    monkeypatch.setattr("custom_components.sensibo_extended.coordinator.time.time", lambda: clock[0])
    monkeypatch.setattr("custom_components.sensibo_extended.coordinator.remote_action", recover)
    monkeypatch.setattr("custom_components.sensibo_extended.coordinator.asyncio.sleep", tick)
    with pytest.raises(asyncio.CancelledError):
        await SensiboCoordinator._remote_loop(coordinator)
    recover.assert_awaited_once_with(coordinator, "remote_cancel", device["id"], {})
    assert transaction["detection"]["next_poll"] >= 1005


@pytest.mark.parametrize(("reported", "actual", "desired"), [(True, False, True), (False, False, True), (False, True, False)])
async def test_remote_power_test_corrects_only_user_confirmed_mismatches(device, reported, actual, desired):
    device["acState"]["on"] = reported
    order = []

    async def correct(device_id, on):
        order.append(("correct", on))

    async def send(device_id, state):
        order.append(("command", state["on"]))

    c = SimpleNamespace(
        _locks={},
        data={device["id"]: device},
        remote_transactions={},
        client=SimpleNamespace(assume_state=AsyncMock(side_effect=correct), set_state=AsyncMock(side_effect=send)),
        save=AsyncMock(),
        _expected={},
        rules=RuleEngine(),
        history=SimpleNamespace(add_event=AsyncMock()),
        refresh_device=AsyncMock(),
    )
    await SensiboCoordinator.command(c, device["id"], {"on": desired}, source="remote_test", actual_on=actual)
    expected = ([("correct", actual)] if reported != actual else []) + [("command", desired)]
    assert order == expected
    c.refresh_device.assert_awaited_once_with(device["id"])


async def test_failed_power_correction_never_sends_or_retries_ir(device):
    from homeassistant.exceptions import HomeAssistantError

    device["acState"]["on"] = True
    c = SimpleNamespace(
        _locks={},
        data={device["id"]: device},
        remote_transactions={},
        client=SimpleNamespace(assume_state=AsyncMock(side_effect=SensiboError("Correction unavailable")), set_state=AsyncMock()),
        save=AsyncMock(),
        _expected={},
        rules=RuleEngine(),
        history=SimpleNamespace(add_event=AsyncMock()),
        refresh_device=AsyncMock(),
    )
    with pytest.raises(HomeAssistantError):
        await SensiboCoordinator.command(c, device["id"], {"on": True}, source="remote_test", actual_on=False)
    c.client.assume_state.assert_awaited_once_with(device["id"], False)
    c.client.set_state.assert_not_awaited()
