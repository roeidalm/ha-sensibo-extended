"""Recoverable remote-setup transaction, with explicit IR testing.

Cloud write adapters are admitted only after their request contracts are verified.
An unavailable adapter fails before any device configuration is modified.
"""

import asyncio
import time

from .api import FeatureUnavailable, SensiboError
from .models import validate_state


async def remote_action(coordinator, operation: str, device_id: str, data: dict):
    if operation == "remote_test":
        return await _remote_action(coordinator, operation, device_id, data)
    if not hasattr(coordinator, "_locks"):
        coordinator._locks = {}
    async with coordinator._locks.setdefault(device_id, asyncio.Lock()):
        return await _remote_action(coordinator, operation, device_id, data)


async def _remote_action(coordinator, operation: str, device_id: str, data: dict):
    transactions = coordinator.remote_transactions
    device = coordinator.data[device_id]
    transaction = transactions.get(device_id)
    if operation == "remote_begin":
        if not transaction:
            transaction = {"original": device.get("remoteFlavor"), "candidate": None, "expires": time.time() + 600}
            transactions[device_id] = transaction
            await coordinator.save()
        return transaction
    if operation == "remote_apply":
        if set(data) != {"profile"} or not isinstance(data.get("profile"), str):
            raise ValueError("Choose one remote profile")
        if not transaction:
            raise ValueError("Start remote setup before selecting a profile")
        adapter = getattr(coordinator.client, "set_remote", None)
        if adapter is None:
            transactions.pop(device_id, None)
            await coordinator.save()
            raise FeatureUnavailable(
                "Remote configuration is waiting for verification of the app's write protocol. Your existing remote has not been changed"
            )
        catalog = await coordinator.client.catalog()
        profiles = {p for group in catalog.get("brands", {}).values() for p in group}
        profiles.update(catalog.get("alternatives", {}).keys())
        profiles.add(transaction["original"])
        if data["profile"] not in profiles:
            raise ValueError("This profile is not in Sensibo's remote catalog")
        # Persist the candidate before the network call: a lost response can still be recovered.
        transaction["candidate"] = data["profile"]
        coordinator.rules.manual(device_id)
        await coordinator.save()
        await adapter(device_id, data["profile"])
        await coordinator.refresh_device(device_id)
        if coordinator.data[device_id].get("remoteFlavor") != data["profile"]:
            raise SensiboError("Sensibo did not confirm the selected profile. Restore the previous profile")
        await coordinator.history.add_event(device_id, "remote_candidate", "manual", {"remoteFlavor": data["profile"]})
        return transaction
    if operation in {"remote_cancel", "remote_detect_cancel"}:
        if not transaction:
            return {"success": True}
        if transaction.get("candidate"):
            adapter = getattr(coordinator.client, "set_remote", None)
            if adapter is None:
                raise FeatureUnavailable("The previous remote cannot be restored with this app protocol yet")
            await adapter(device_id, transaction["original"])
            await coordinator.refresh_device(device_id)
            if coordinator.data[device_id].get("remoteFlavor") != transaction["original"]:
                raise SensiboError("The previous profile was not confirmed. Keep this recovery screen open")
        transactions.pop(device_id, None)
        await coordinator.save()
        return {"success": True}
    if operation == "remote_commit":
        if not transaction or not transaction.get("candidate"):
            raise ValueError("Select and test a profile before saving")
        await coordinator.refresh_device(device_id)
        if coordinator.data[device_id].get("remoteFlavor") != transaction["candidate"]:
            raise SensiboError("The profile changed outside this setup. Refresh before saving")
        transactions.pop(device_id, None)
        await coordinator.save()
        return {"success": True}
    if operation == "remote_test":
        if set(data) != {"state"} or not transaction or not transaction.get("candidate"):
            raise ValueError("Select a profile before sending a test command")
        validate_state(device, data["state"])
        await coordinator.command(device_id, data["state"], source="remote_test")
        return {"success": True}
    if operation.startswith("remote_detect_"):
        adapter = getattr(coordinator.client, "remote_detection", None)
        if adapter is None:
            raise FeatureUnavailable(
                "Physical remote detection is waiting for verification of the app protocol. Manual control is unchanged"
            )
        return await adapter(device_id, operation, transaction)
    raise ValueError("Unsupported remote setup operation")
