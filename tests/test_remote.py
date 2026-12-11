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
