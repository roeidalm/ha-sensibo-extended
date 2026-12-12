"""Wizard recovery, explicit IR, and refusal to use unverified cloud write contracts."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from custom_components.sensibo_extended.api import FeatureUnavailable, UncertainCommand
from custom_components.sensibo_extended.remote import remote_action
from custom_components.sensibo_extended.rules import RuleEngine


def coordinator(device):
    client = SimpleNamespace(catalog=AsyncMock(return_value={"brands": {"Example": ["Example Profile", "Alternate"]}}))
    c = SimpleNamespace(
        client=client,
        data={device["id"]: device},
        remote_transactions={},
        rules=RuleEngine(),
        save=AsyncMock(),
        refresh_device=AsyncMock(),
        history=SimpleNamespace(add_event=AsyncMock()),
        command=AsyncMock(),
    )
    return c


async def test_unverified_adapter_never_sends_write(device):
    c = coordinator(device)
    await remote_action(c, "remote_begin", device["id"], {})
    with pytest.raises(FeatureUnavailable):
        await remote_action(c, "remote_apply", device["id"], {"profile": "Alternate"})
    assert not c.remote_transactions
    c.command.assert_not_called()
    await remote_action(c, "remote_cancel", device["id"], {})
    assert not c.remote_transactions


async def test_apply_test_cancel_and_original_restored(device):
    c = coordinator(device)

    async def set_remote(device_id, profile):
        c.data[device_id]["remoteFlavor"] = profile

    c.client.set_remote = AsyncMock(side_effect=set_remote)
    await remote_action(c, "remote_begin", device["id"], {})
    await remote_action(c, "remote_apply", device["id"], {"profile": "Alternate"})
    c.command.assert_not_called()
    assert device["remoteFlavor"] == "Alternate"
    await remote_action(c, "remote_test", device["id"], {"state": {"on": False}})
    c.command.assert_awaited_once()
    await remote_action(c, "remote_cancel", device["id"], {})
    assert device["remoteFlavor"] == "Example Profile"
    assert not c.remote_transactions


async def test_lost_write_response_retains_recovery_record(device):
    c = coordinator(device)
    c.client.set_remote = AsyncMock(side_effect=UncertainCommand("Unknown result"))
    await remote_action(c, "remote_begin", device["id"], {})
    with pytest.raises(UncertainCommand):
        await remote_action(c, "remote_apply", device["id"], {"profile": "Alternate"})
    assert c.remote_transactions[device["id"]]["original"] == "Example Profile"
    assert c.remote_transactions[device["id"]]["candidate"] == "Alternate"
    c.client.set_remote.assert_awaited_once()


async def test_commit_rejects_profile_changed_in_another_app(device):
    c = coordinator(device)
    c.remote_transactions[device["id"]] = {"original": "Example Profile", "candidate": "Alternate"}
    with pytest.raises(Exception, match="changed outside"):
        await remote_action(c, "remote_commit", device["id"], {})
    assert c.remote_transactions


async def test_detection_start_persists_original_and_never_restarts_an_active_session(device):
    c = coordinator(device)

    async def start(device_id, operation, transaction):
        assert c.save.await_count >= 1
        assert transaction["original"] == "Example Profile"
        return {"recognition_id": "42"}

    c.client.remote_detection = AsyncMock(side_effect=start)
    transaction = await remote_action(c, "remote_detect_start", device["id"], {})
    assert transaction["detection"]["signal_count"] is None
    assert transaction["detection"]["state"] == "listening"
    with pytest.raises(ValueError, match="Finish or restore"):
        await remote_action(c, "remote_detect_start", device["id"], {})
    with pytest.raises(ValueError, match="finish"):
        await remote_action(c, "remote_commit", device["id"], {})
    c.client.remote_detection.assert_awaited_once()
    c.command.assert_not_called()


async def test_detection_uncertain_start_keeps_recovery_and_does_not_retry(device):
    c = coordinator(device)
    c.client.remote_detection = AsyncMock(side_effect=UncertainCommand("Unknown result"))
    with pytest.raises(UncertainCommand):
        await remote_action(c, "remote_detect_start", device["id"], {})
    assert c.remote_transactions[device["id"]]["detection"]["state"] == "uncertain"
    with pytest.raises(ValueError):
        await remote_action(c, "remote_detect_start", device["id"], {})
    c.client.remote_detection.assert_awaited_once()
    c.command.assert_not_called()


async def test_detection_rejected_before_start_leaves_no_recovery_session(device):
    from custom_components.sensibo_extended.api import RateLimited

    c = coordinator(device)
    c.client.remote_detection = AsyncMock(side_effect=RateLimited(30))
    with pytest.raises(RateLimited):
        await remote_action(c, "remote_detect_start", device["id"], {})
    assert not c.remote_transactions


async def test_detection_found_profile_requires_fresh_cloud_confirmation(device):
    c = coordinator(device)
    c.client.remote_detection = AsyncMock(
        side_effect=[
            {"recognition_id": "42"},
            {"remote_found": True, "is_running": True, "signal_count": 1},
        ]
    )
    await remote_action(c, "remote_detect_start", device["id"], {})
    device["remoteFlavor"] = "Alternate"
    transaction = await remote_action(c, "remote_detect_poll", device["id"], {})
    assert transaction["candidate"] == "Alternate"
    assert transaction["detection"]["state"] == "found"
    await remote_action(c, "remote_commit", device["id"], {})
    assert not c.remote_transactions
    c.command.assert_not_called()


async def test_cancellation_retains_recovery_until_cloud_recognition_stops(device, monkeypatch):
    import asyncio
    import json
    from unittest.mock import Mock

    from custom_components.sensibo_extended.coordinator import SensiboCoordinator

    now = [1700000000.0]
    monkeypatch.setattr("custom_components.sensibo_extended.remote.time.time", lambda: now[0])
    c = coordinator(device)
    c.client.remote_detection = AsyncMock(
        side_effect=[
            {"recognition_id": "42"},
            {"remote_found": False, "is_running": True, "signal_count": 0},
            {"remote_found": True, "is_running": True, "signal_count": 1},
        ]
    )

    async def set_remote(device_id, profile):
        device["remoteFlavor"] = profile

    c.client.set_remote = AsyncMock(side_effect=set_remote)
    await remote_action(c, "remote_detect_start", device["id"], {})
    device["remoteFlavor"] = "Alternate"
    result = await remote_action(c, "remote_detect_cancel", device["id"], {})
    assert not result["success"]
    assert device["remoteFlavor"] == "Example Profile"
    assert c.remote_transactions[device["id"]]["cancel_requested"]
    # Simulate HA restart: only JSON data survives, and the cloud then chooses a profile.
    c.remote_transactions = json.loads(json.dumps(c.remote_transactions))
    c.async_update_listeners = Mock()
    device["remoteFlavor"] = "Alternate"
    now[0] += 31

    async def stop_after_one_iteration(_seconds):
        raise asyncio.CancelledError

    monkeypatch.setattr("custom_components.sensibo_extended.coordinator.asyncio.sleep", stop_after_one_iteration)
    with pytest.raises(asyncio.CancelledError):
        await SensiboCoordinator._remote_loop(c)
    assert device["remoteFlavor"] == "Example Profile"
    assert not c.remote_transactions
    assert c.client.set_remote.await_count == 2
    c.command.assert_not_called()


async def test_uncertain_detection_recovery_requires_wait_and_explicit_restore(device, monkeypatch):
    c = coordinator(device)
    c.client.remote_detection = AsyncMock(side_effect=UncertainCommand("Unknown result"))
    with pytest.raises(UncertainCommand):
        await remote_action(c, "remote_detect_start", device["id"], {})
    with pytest.raises(ValueError, match="still active"):
        await remote_action(c, "remote_cancel", device["id"], {"close_recovery": True})
    transaction = c.remote_transactions[device["id"]]
    monkeypatch.setattr("custom_components.sensibo_extended.remote.time.time", lambda: transaction["expires"] + 1)
    await remote_action(c, "remote_cancel", device["id"], {"close_recovery": True})
    assert not c.remote_transactions
    assert c.refresh_device.await_count == 2
    c.client.remote_detection.assert_awaited_once()
    c.command.assert_not_called()


async def test_detection_status_polls_are_coalesced_and_zero_signals_do_not_enable_ir(device):
    c = coordinator(device)
    c.client.remote_detection = AsyncMock(
        side_effect=[
            {"recognition_id": "42"},
            {"remote_found": False, "is_running": True, "signal_count": 0},
        ]
    )
    await remote_action(c, "remote_detect_start", device["id"], {})
    await remote_action(c, "remote_detect_poll", device["id"], {})
    await remote_action(c, "remote_detect_poll", device["id"], {})
    assert c.client.remote_detection.await_count == 2
    assert c.remote_transactions[device["id"]]["candidate"] is None
    with pytest.raises(ValueError, match="finish"):
        await remote_action(c, "remote_test", device["id"], {"state": {"on": False}})
    c.command.assert_not_called()


async def test_expired_recognition_restores_profile_even_when_status_is_unavailable(device):
    import time

    c = coordinator(device)
    c.client.remote_detection = AsyncMock(side_effect=[{"recognition_id": "42"}, FeatureUnavailable("Session unavailable")])

    async def set_remote(device_id, profile):
        device["remoteFlavor"] = profile

    c.client.set_remote = AsyncMock(side_effect=set_remote)
    await remote_action(c, "remote_detect_start", device["id"], {})
    transaction = c.remote_transactions[device["id"]]
    transaction["expires"] = time.time() - 1
    device["remoteFlavor"] = "Alternate"
    with pytest.raises(FeatureUnavailable):
        await remote_action(c, "remote_detect_poll", device["id"], {})
    assert device["remoteFlavor"] == "Example Profile"
    assert c.remote_transactions[device["id"]]["cancel_requested"]
    c.command.assert_not_called()


async def test_admin_can_close_running_recovery_only_after_guard_period(device, monkeypatch):
    c = coordinator(device)
    c.client.remote_detection = AsyncMock(
        side_effect=[
            {"recognition_id": "42"},
            {"remote_found": False, "is_running": True, "signal_count": 0},
        ]
    )
    await remote_action(c, "remote_detect_start", device["id"], {})
    await remote_action(c, "remote_detect_poll", device["id"], {})
    with pytest.raises(ValueError, match="still active"):
        await remote_action(c, "remote_cancel", device["id"], {"close_recovery": True})
    expires = c.remote_transactions[device["id"]]["expires"]
    monkeypatch.setattr("custom_components.sensibo_extended.remote.time.time", lambda: expires + 1)
    await remote_action(c, "remote_cancel", device["id"], {"close_recovery": True})
    assert not c.remote_transactions
    assert c.history.add_event.call_args.args[1] == "remote_recovery_closed"
    assert c.history.add_event.call_args.args[3]["cloud_completion_confirmed"] is False
    assert c.client.remote_detection.await_count == 2
    c.command.assert_not_called()


async def test_cancelled_session_has_idle_interval_before_followup(device, monkeypatch):
    now = [1700000000.0]
    monkeypatch.setattr("custom_components.sensibo_extended.remote.time.time", lambda: now[0])
    c = coordinator(device)
    c.client.remote_detection = AsyncMock(
        side_effect=[
            {"recognition_id": "42"},
            {"remote_found": False, "is_running": True, "signal_count": 0},
            {"remote_found": False, "is_running": False, "signal_count": 0},
        ]
    )
    await remote_action(c, "remote_detect_start", device["id"], {})
    await remote_action(c, "remote_detect_cancel", device["id"], {})
    now[0] += 1
    await remote_action(c, "remote_detect_poll", device["id"], {})
    assert c.client.remote_detection.await_count == 2
    now[0] += 30
    await remote_action(c, "remote_detect_poll", device["id"], {})
    assert not c.remote_transactions
    assert c.client.remote_detection.await_count == 3
    c.command.assert_not_called()


@pytest.mark.parametrize("actual", [None, 0, "off", True])
async def test_power_test_rejects_invalid_or_unobservable_actual_state(device, actual):
    c = coordinator(device)
    c.remote_transactions[device["id"]] = {"original": "Example Profile", "candidate": "Example Profile"}
    with pytest.raises(ValueError):
        await remote_action(c, "remote_test", device["id"], {"state": {"on": True}, "actual_on": actual})
    c.command.assert_not_awaited()


async def test_power_test_passes_explicit_actual_state_to_locked_command(device):
    c = coordinator(device)
    c.remote_transactions[device["id"]] = {"original": "Example Profile", "candidate": "Example Profile"}
    await remote_action(c, "remote_test", device["id"], {"state": {"on": True}, "actual_on": False})
    c.command.assert_awaited_once_with(device["id"], {"on": True}, source="remote_test", actual_on=False)
