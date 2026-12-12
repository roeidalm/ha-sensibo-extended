"""Recoverable remote-setup transaction, with explicit IR testing.

Cloud write adapters are admitted only after their request contracts are verified.
An unavailable adapter fails before any device configuration is modified.
"""

import asyncio
import time

from .api import AuthenticationError, FeatureUnavailable, RateLimited, SensiboError
from .models import validate_state


async def remote_action(coordinator, operation: str, device_id: str, data: dict):
    if operation.startswith("remote_manual_"):
        from .manual_remote import manual_action

        return await manual_action(coordinator, operation, device_id, data)
    if operation in {"remote_test", "remote_status"}:
        return await _remote_action(coordinator, operation, device_id, data)
    if not hasattr(coordinator, "_locks"):
        coordinator._locks = {}
    async with coordinator._locks.setdefault(device_id, asyncio.Lock()):
        return await _remote_action(coordinator, operation, device_id, data)


async def _remote_action(coordinator, operation: str, device_id: str, data: dict):
    transactions = coordinator.remote_transactions
    device = coordinator.data[device_id]
    transaction = transactions.get(device_id)
    if operation == "remote_status":
        if data:
            raise ValueError("Unexpected request fields")
        return {"transaction": transaction}
    if operation == "remote_detect_start":
        if data or transaction:
            raise ValueError("Finish or restore the current remote setup before starting detection")
        adapter = getattr(coordinator.client, "remote_detection", None)
        if adapter is None:
            raise FeatureUnavailable("Physical remote recognition is unavailable")
        await coordinator.refresh_device(device_id)
        original = coordinator.data[device_id].get("remoteFlavor")
        if not isinstance(original, str) or not original:
            raise ValueError("The current remote profile must be known before recognition can start")
        transaction = {
            "original": original,
            "candidate": None,
            "expires": time.time() + 600,
            "detection": {"state": "starting", "signal_count": None, "is_running": None},
        }
        transactions[device_id] = transaction
        coordinator.rules.manual(device_id)
        await coordinator.save()
        try:
            result = await adapter(device_id, operation, transaction)
        except AuthenticationError, FeatureUnavailable, RateLimited:
            transactions.pop(device_id, None)
            await coordinator.save()
            raise
        except Exception:
            # Never repeat a start whose response may have been lost.
            transaction["detection"]["state"] = "uncertain"
            await coordinator.save()
            raise
        transaction["recognition_id"] = result["recognition_id"]
        transaction["detection"]["state"] = "listening"
        await coordinator.save()
        return transaction
    if operation == "remote_detect_poll":
        if data or not transaction or not transaction.get("recognition_id"):
            raise ValueError("No confirmed recognition session is available to check")
        return await _poll_detection(coordinator, device_id, transaction)
    if operation == "remote_begin":
        if data:
            raise ValueError("Unexpected request fields")
        if not transaction:
            transaction = {"original": device.get("remoteFlavor"), "candidate": None, "expires": time.time() + 600}
            transactions[device_id] = transaction
            await coordinator.save()
        return transaction
    if operation in {"remote_apply", "remote_test", "remote_commit"} and (transaction or {}).get("manual"):
        raise ValueError("Continue using the guided manual setup")
    if operation == "remote_apply":
        if transaction and transaction.get("detection"):
            raise ValueError("Finish physical remote recognition before selecting another profile")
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
        if set(data) - {"close_recovery"} or ("close_recovery" in data and type(data["close_recovery"]) is not bool):
            raise ValueError("Unexpected request fields")
        if not transaction:
            return {"success": True}
        if data.get("close_recovery"):
            if time.time() < transaction.get("expires", 0):
                raise ValueError("Recognition is still active. Keep the recovery record")
            await _restore(coordinator, device_id, transaction)
            await coordinator.history.add_event(
                device_id,
                "remote_recovery_closed",
                "manual",
                {"previous_profile": transaction["original"], "cloud_completion_confirmed": False},
            )
            transactions.pop(device_id, None)
            await coordinator.save()
            return {"success": True}
        if transaction.get("detection"):
            transaction["cancel_requested"] = True
            await coordinator.save()
            await _restore(coordinator, device_id, transaction)
            if transaction.get("recognition_id"):
                # The app only cancels its local timer. Wait for a verified terminal
                # cloud state before forgetting the original profile.
                await _poll_detection(coordinator, device_id, transaction, force=True)
                return {"success": device_id not in transactions, "transaction": transactions.get(device_id)}
            raise SensiboError(
                "The previous profile was restored, but the recognition start was not confirmed. "
                "Keep the recovery record; do not start another detection"
            )
        await _restore(coordinator, device_id, transaction)
        transactions.pop(device_id, None)
        await coordinator.save()
        return {"success": True}
    if operation == "remote_commit":
        if data:
            raise ValueError("Unexpected request fields")
        if (
            transaction
            and transaction.get("detection")
            and (transaction["detection"].get("state") != "found" or transaction.get("cancel_requested"))
        ):
            raise ValueError("Wait for recognition to finish before saving a profile")
        if not transaction or not transaction.get("candidate"):
            raise ValueError("Select and test a profile before saving")
        await coordinator.refresh_device(device_id)
        if coordinator.data[device_id].get("remoteFlavor") != transaction["candidate"]:
            raise SensiboError("The profile changed outside this setup. Refresh before saving")
        transactions.pop(device_id, None)
        await coordinator.save()
        return {"success": True}
    if operation == "remote_test":
        if (
            transaction
            and transaction.get("detection")
            and (transaction["detection"].get("state") != "found" or transaction.get("cancel_requested"))
        ):
            raise ValueError("Wait for recognition to finish before sending a test")
        if set(data) not in ({"state"}, {"state", "actual_on"}) or not transaction or not transaction.get("candidate"):
            raise ValueError("Select a profile before sending a test command")
        if "actual_on" in data and (
            type(data["actual_on"]) is not bool
            or not isinstance(data["state"], dict)
            or set(data["state"]) != {"on"}
            or data["state"]["on"] == data["actual_on"]
        ):
            raise ValueError("Confirm the actual AC power state before testing")
        validate_state(device, data["state"])
        kwargs = {"source": "remote_test"}
        if "actual_on" in data:
            kwargs["actual_on"] = data["actual_on"]
        await coordinator.command(device_id, data["state"], **kwargs)
        return {"success": True}
    raise ValueError("Unsupported remote setup operation")


async def _restore(coordinator, device_id: str, transaction: dict) -> None:
    """Refresh first: recognition can change the profile without a local apply."""
    await coordinator.refresh_device(device_id)
    if coordinator.data[device_id].get("remoteFlavor") == transaction["original"]:
        return
    adapter = getattr(coordinator.client, "set_remote", None)
    if adapter is None:
        raise FeatureUnavailable("The previous remote cannot be restored with this app protocol yet")
    await adapter(device_id, transaction["original"])
    await coordinator.refresh_device(device_id)
    if coordinator.data[device_id].get("remoteFlavor") != transaction["original"]:
        raise SensiboError("The previous profile was not confirmed. Keep this recovery screen open")


async def _poll_detection(coordinator, device_id: str, transaction: dict, *, force: bool = False) -> dict:
    now = time.time()
    detection = transaction["detection"]
    if not force and (now - detection.get("polled_at", 0) < 1 or now < detection.get("next_poll", 0)):
        return transaction
    if now >= transaction["expires"]:
        transaction["cancel_requested"] = True
        await coordinator.save()
        await _restore(coordinator, device_id, transaction)
    detection["polled_at"] = now
    result = await coordinator.client.remote_detection(device_id, "remote_detect_poll", transaction)
    detection.update(result)
    detection.pop("error", None)
    if result["remote_found"]:
        await coordinator.refresh_device(device_id)
        candidate = coordinator.data[device_id].get("remoteFlavor")
        if not isinstance(candidate, str) or not candidate:
            raise SensiboError("Sensibo detected a remote but has not confirmed its profile")
        if transaction.get("candidate") != candidate:
            transaction["candidate"] = candidate
            await coordinator.history.add_event(device_id, "remote_detected", "manual", {"remoteFlavor": candidate})
    # The native app treats remoteFound as terminal even while isRunning is true.
    detection["state"] = "found" if result["remote_found"] else "listening" if result["is_running"] else "failed"
    if transaction.get("cancel_requested"):
        detection["state"] = "cancelling"
        await coordinator.save()
        await _restore(coordinator, device_id, transaction)
        if result["remote_found"] or not result["is_running"]:
            coordinator.remote_transactions.pop(device_id, None)
        else:
            # Native cancellation stops its timer. Leave an idle interval rather
            # than keeping an uncertain server-side session busy with requests.
            detection["next_poll"] = now + 30
    await coordinator.save()
    return transaction
