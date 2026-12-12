"""User-paced remote matching without a physical handset. No automatic IR retries."""

import asyncio
import time
from uuid import uuid4

from .api import SensiboError
from .remote import _restore


def _record(coordinator, device_id, data):
    transaction = coordinator.remote_transactions.get(device_id)
    manual = (transaction or {}).get("manual")
    if (
        not manual
        or data.get("setup_id") != manual["id"]
        or type(data.get("index")) is not int
        or data["index"] != manual["index"]
        or time.time() >= transaction["expires"]
    ):
        raise ValueError("This remote setup changed or expired. Refresh before continuing")
    return transaction, manual


async def manual_action(coordinator, operation, device_id, data):
    if not hasattr(coordinator, "_locks"):
        coordinator._locks = {}
    if operation == "remote_manual_test":
        return await _test(coordinator, device_id, data)
    async with coordinator._locks.setdefault(device_id, asyncio.Lock()):
        if operation == "remote_manual_start":
            if set(data) not in ({"brand"}, {"brand", "profile"}) or not isinstance(data.get("brand"), str) or not data["brand"]:
                raise ValueError("Choose an AC manufacturer")
            if device_id in coordinator.remote_transactions:
                raise ValueError("Finish or restore the current setup before starting another")
            catalog = await coordinator.client.catalog()
            profiles = (catalog.get("brands") or {}).get(data["brand"])
            if not isinstance(profiles, list) or not profiles:
                raise ValueError("This manufacturer has no available remote profiles")
            profiles = list(dict.fromkeys(p for p in profiles if isinstance(p, str) and p and len(p) <= 200))
            if not profiles:
                raise ValueError("This manufacturer has no available remote profiles")
            if "profile" in data:
                if data["profile"] not in profiles:
                    raise ValueError("Choose a profile belonging to this manufacturer")
                profiles = [data["profile"]]
            await coordinator.refresh_device(device_id)
            original = coordinator.data[device_id].get("remoteFlavor")
            if not isinstance(original, str) or not original:
                raise ValueError("The current profile must be known before matching can start")
            if original in profiles:
                profiles = [original] + [p for p in profiles if p != original]
            transaction = {
                "original": original,
                "candidate": None,
                "expires": time.time() + 600,
                "manual": {"id": uuid4().hex, "brand": data["brand"], "profiles": profiles, "index": 0, "stage": "ready"},
            }
            coordinator.remote_transactions[device_id] = transaction
            coordinator.rules.manual(device_id)
            await coordinator.save()
            return transaction
        if (
            operation != "remote_manual_response"
            or set(data) != {"setup_id", "index", "worked"}
            or type(data.get("worked")) is not bool
        ):
            raise ValueError("Confirm whether the AC actually responded")
        transaction, manual = _record(coordinator, device_id, data)
        if manual["stage"] != "awaiting_response":
            raise ValueError("Send and observe the current test before answering")
        profile = manual["profiles"][manual["index"]]
        if data["worked"]:
            await coordinator.refresh_device(device_id)
            if coordinator.data[device_id].get("remoteFlavor") != profile:
                raise SensiboError("The remote profile changed outside this setup. Restore before continuing")
            await coordinator.history.add_event(device_id, "remote_confirmed", "manual", {"remoteFlavor": profile})
            coordinator.remote_transactions.pop(device_id)
            await coordinator.save()
            return {"success": True}
        # A rejected candidate is restored before the next candidate is offered.
        manual["stage"] = "restoring"
        await coordinator.save()
        try:
            await _restore(coordinator, device_id, transaction)
        except Exception:
            manual["stage"] = "uncertain"
            await coordinator.save()
            raise
        await coordinator.history.add_event(device_id, "remote_rejected", "manual", {"remoteFlavor": profile})
        transaction["candidate"] = None
        transaction["expires"] = time.time() + 600
        if manual["index"] + 1 < len(manual["profiles"]):
            manual["index"] += 1
            manual["stage"] = "ready"
        else:
            manual["stage"] = "exhausted"
        await coordinator.save()
        return transaction


async def _test(coordinator, device_id, data):
    if set(data) != {"setup_id", "index", "actual_on"} or type(data.get("actual_on")) is not bool:
        raise ValueError("Confirm the actual AC power state before testing")
    async with coordinator._locks.setdefault(device_id, asyncio.Lock()):
        transaction, manual = _record(coordinator, device_id, data)
        if manual["stage"] != "ready":
            raise ValueError("The current candidate was already sent or is awaiting recovery")
        profile = manual["profiles"][manual["index"]]
        transaction["candidate"] = profile
        manual["stage"] = "applying"
        await coordinator.save()
        try:
            await coordinator.refresh_device(device_id)
            if coordinator.data[device_id].get("remoteFlavor") != profile:
                await coordinator.client.set_remote(device_id, profile)
            await coordinator.refresh_device(device_id)
            if coordinator.data[device_id].get("remoteFlavor") != profile:
                raise SensiboError("Sensibo did not confirm the candidate. Restore the previous profile")
            manual["stage"] = "testing"
            await coordinator.save()
        except Exception:
            manual["stage"] = "uncertain"
            await coordinator.save()
            raise
    try:
        await coordinator.command(
            device_id,
            {"on": not data["actual_on"]},
            source="remote_test",
            actual_on=data["actual_on"],
            manual_context=(manual["id"], manual["index"]),
        )
    except Exception:
        async with coordinator._locks[device_id]:
            if coordinator.remote_transactions.get(device_id) is transaction:
                manual["stage"] = "uncertain"
                await coordinator.save()
        raise
    async with coordinator._locks[device_id]:
        if coordinator.remote_transactions.get(device_id) is transaction:
            manual["stage"] = "awaiting_response"
            manual["last_test_on"] = not data["actual_on"]
            transaction["expires"] = time.time() + 600
            await coordinator.save()
    return {"success": True}
