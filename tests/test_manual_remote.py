"""Manual matching uses fake devices only; never sends real IR."""

import asyncio
import json
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.sensibo_extended.api import SensiboError, UncertainCommand
from custom_components.sensibo_extended.coordinator import SensiboCoordinator
from custom_components.sensibo_extended.remote import remote_action
from custom_components.sensibo_extended.rules import RuleEngine


@pytest.fixture
def c(device):
    async def select(device_id, profile):
        device["remoteFlavor"] = profile

    async def power(device_id, state):
        device["acState"].update(state)

    async def correct(device_id, on):
        device["acState"]["on"] = on

    result = SimpleNamespace(
        data={device["id"]: device},
        _locks={},
        _expected={},
        remote_transactions={},
        client=SimpleNamespace(
            catalog=AsyncMock(
                return_value={"brands": {"Example": ["Candidate A", "Candidate B", "Candidate A"], "Other": ["Other Profile"]}}
            ),
            set_remote=AsyncMock(side_effect=select),
            set_state=AsyncMock(side_effect=power),
            assume_state=AsyncMock(side_effect=correct),
        ),
        rules=RuleEngine(),
        save=AsyncMock(),
        refresh_device=AsyncMock(),
        history=SimpleNamespace(add_event=AsyncMock(), initialize=AsyncMock()),
        async_update_listeners=lambda: None,
    )

    async def command(device_id, state, **kwargs):
        return await SensiboCoordinator.command(result, device_id, state, **kwargs)

    result.command = command
    return result


async def start(c, device, **data):
    await remote_action(c, "remote_manual_start", device["id"], {"brand": "Example", **data})
    return c.remote_transactions[device["id"]]


def context(tx, **data):
    m = tx["manual"]
    return {"setup_id": m["id"], "index": m["index"], **data}


async def test_brand_selection_preserves_original_and_sends_no_commands(c, device):
    tx = await start(c, device)
    assert tx["original"] == "Example Profile"
    assert tx["manual"]["profiles"] == ["Candidate A", "Candidate B"]
    assert tx["manual"]["stage"] == "ready"
    c.client.set_remote.assert_not_awaited()
    c.client.set_state.assert_not_awaited()


async def test_one_command_per_confirmation_and_no_automatic_next(c, device):
    tx = await start(c, device)
    await remote_action(c, "remote_manual_test", device["id"], context(tx, actual_on=False))
    c.client.set_remote.assert_awaited_once_with(device["id"], "Candidate A")
    c.client.set_state.assert_awaited_once_with(device["id"], {"on": True})
    assert tx["manual"]["stage"] == "awaiting_response"
    with pytest.raises(ValueError):
        await remote_action(c, "remote_manual_test", device["id"], context(tx, actual_on=False))
    assert c.client.set_state.await_count == 1


async def test_no_restores_original_then_offers_next_without_ir(c, device):
    tx = await start(c, device)
    old = context(tx, worked=False)
    await remote_action(c, "remote_manual_test", device["id"], context(tx, actual_on=False))
    await remote_action(c, "remote_manual_response", device["id"], old)
    assert device["remoteFlavor"] == "Example Profile"
    assert tx["manual"]["index"] == 1
    assert tx["manual"]["stage"] == "ready"
    assert tx["candidate"] is None
    assert c.client.set_state.await_count == 1
    with pytest.raises(ValueError):
        await remote_action(c, "remote_manual_response", device["id"], old)


async def test_yes_keeps_only_the_profile_that_was_tested(c, device):
    tx = await start(c, device)
    await remote_action(c, "remote_manual_test", device["id"], context(tx, actual_on=False))
    await remote_action(c, "remote_manual_response", device["id"], context(tx, worked=True))
    assert not c.remote_transactions
    assert device["remoteFlavor"] == "Candidate A"
    assert c.client.set_state.await_count == 1


async def test_all_candidates_rejected_restores_and_stops(c, device):
    tx = await start(c, device)
    for actual in (False, True):
        await remote_action(c, "remote_manual_test", device["id"], context(tx, actual_on=actual))
        await remote_action(c, "remote_manual_response", device["id"], context(tx, worked=False))
    assert tx["manual"]["stage"] == "exhausted"
    assert device["remoteFlavor"] == "Example Profile"
    assert c.client.set_state.await_count == 2
    with pytest.raises(ValueError):
        await remote_action(c, "remote_manual_test", device["id"], context(tx, actual_on=False))


async def test_known_profile_limits_the_candidate_list(c, device):
    tx = await start(c, device, profile="Candidate B")
    assert tx["manual"]["profiles"] == ["Candidate B"]
    await remote_action(c, "remote_manual_test", device["id"], context(tx, actual_on=False))
    c.client.set_remote.assert_awaited_once_with(device["id"], "Candidate B")


@pytest.mark.parametrize(
    "data",
    [
        {"brand": "Unknown"},
        {"brand": ""},
        {"brand": "Example", "profile": "Other Profile"},
        {"brand": None},
        {"brand": "Example", "extra": True},
    ],
)
async def test_invalid_catalog_choice_cannot_start(c, device, data):
    c.client.catalog.return_value["brands"][""] = ["Default profile"]
    with pytest.raises(ValueError):
        await remote_action(c, "remote_manual_start", device["id"], data)
    assert not c.remote_transactions
    c.client.set_state.assert_not_awaited()
    c.client.set_remote.assert_not_awaited()


async def test_response_requires_a_confirmed_test(c, device):
    tx = await start(c, device)
    with pytest.raises(ValueError):
        await remote_action(c, "remote_manual_response", device["id"], context(tx, worked=True))
    assert tx["manual"]["stage"] == "ready"


async def test_uncertain_profile_write_never_sends_ir_or_replays(c, device):
    tx = await start(c, device)
    c.client.set_remote.side_effect = UncertainCommand("Response lost")
    with pytest.raises(UncertainCommand):
        await remote_action(c, "remote_manual_test", device["id"], context(tx, actual_on=False))
    assert tx["manual"]["stage"] == "uncertain"
    c.client.set_state.assert_not_awaited()
    with pytest.raises(ValueError):
        await remote_action(c, "remote_manual_test", device["id"], context(tx, actual_on=False))
    assert c.client.set_remote.await_count == 1


async def test_uncertain_ir_requires_recovery_instead_of_resend(c, device):
    tx = await start(c, device)
    c.client.set_state.side_effect = UncertainCommand("Response lost")
    with pytest.raises(HomeAssistantError):
        await remote_action(c, "remote_manual_test", device["id"], context(tx, actual_on=False))
    assert tx["manual"]["stage"] == "uncertain"
    with pytest.raises(ValueError):
        await remote_action(c, "remote_manual_test", device["id"], context(tx, actual_on=False))
    assert c.client.set_state.await_count == 1
    await remote_action(c, "remote_cancel", device["id"], {})
    assert device["remoteFlavor"] == "Example Profile"
    assert not c.remote_transactions


async def test_external_profile_change_prevents_acceptance(c, device):
    tx = await start(c, device)
    await remote_action(c, "remote_manual_test", device["id"], context(tx, actual_on=False))
    device["remoteFlavor"] = "Other Profile"
    with pytest.raises(SensiboError):
        await remote_action(c, "remote_manual_response", device["id"], context(tx, worked=True))
    assert device["id"] in c.remote_transactions


async def test_cancel_before_the_locked_power_command_prevents_ir(c, device):
    tx = await start(c, device)
    original = c.command

    async def cancelled(device_id, state, **kwargs):
        await remote_action(c, "remote_cancel", device_id, {})
        return await original(device_id, state, **kwargs)

    c.command = cancelled
    with pytest.raises(HomeAssistantError):
        await remote_action(c, "remote_manual_test", device["id"], context(tx, actual_on=False))
    assert not c.remote_transactions
    c.client.set_state.assert_not_awaited()
    assert device["remoteFlavor"] == "Example Profile"


async def test_simultaneous_test_requests_send_only_once(c, device):
    tx = await start(c, device)
    entered = asyncio.Event()
    release = asyncio.Event()
    original = c.client.set_remote.side_effect

    async def select(device_id, profile):
        entered.set()
        await release.wait()
        await original(device_id, profile)

    c.client.set_remote.side_effect = select
    first = asyncio.create_task(remote_action(c, "remote_manual_test", device["id"], context(tx, actual_on=False)))
    await entered.wait()
    second = asyncio.create_task(remote_action(c, "remote_manual_test", device["id"], context(tx, actual_on=False)))
    release.set()
    results = await asyncio.gather(first, second, return_exceptions=True)
    assert sum(isinstance(r, ValueError) for r in results) == 1
    assert c.client.set_state.await_count == 1


@pytest.mark.parametrize("stage", ["ready", "awaiting_response", "applying", "testing", "restoring"])
async def test_restart_resumes_progress_without_sending_commands(c, device, stage):
    tx = await start(c, device)
    tx["manual"]["stage"] = stage
    persisted = json.loads(json.dumps({"devices": {}, "rules": {}, "remote_transactions": c.remote_transactions}))
    c.store = SimpleNamespace(async_load=AsyncMock(return_value=persisted))
    await SensiboCoordinator.initialize(c)
    expected = "uncertain" if stage in {"applying", "testing", "restoring"} else stage
    assert c.remote_transactions[device["id"]]["manual"]["stage"] == expected
    c.client.set_state.assert_not_awaited()
    c.client.set_remote.assert_not_awaited()


async def test_expired_manual_setup_restores_without_ir(c, device, monkeypatch):
    tx = await start(c, device)
    tx["expires"] = time.time() - 1
    device["remoteFlavor"] = "Candidate A"

    async def stop(_seconds):
        raise asyncio.CancelledError

    monkeypatch.setattr("custom_components.sensibo_extended.coordinator.asyncio.sleep", stop)
    with pytest.raises(asyncio.CancelledError):
        await SensiboCoordinator._remote_loop(c)
    assert not c.remote_transactions
    assert device["remoteFlavor"] == "Example Profile"
    c.client.set_state.assert_not_awaited()


@pytest.mark.parametrize(
    "operation,data",
    [("remote_apply", {"profile": "Candidate B"}), ("remote_test", {"state": {"on": True}}), ("remote_commit", {})],
)
async def test_legacy_actions_cannot_bypass_manual_progress(c, device, operation, data):
    await start(c, device)
    with pytest.raises(ValueError):
        await remote_action(c, operation, device["id"], data)
    c.client.set_state.assert_not_awaited()
