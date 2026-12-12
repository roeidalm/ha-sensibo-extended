"""Independent, resumable read-only history imports within account permissions."""

import asyncio
import time

from .api import AuthenticationError, FeatureUnavailable, RateLimited, SensiboError
from .statistics import publish_statistics


async def import_history(c, days=1, device_id=None, *, full=False):
    if c.import_status.get("running"):
        return c.import_status
    days = 7300 if full else max(1, min(int(days), 36500))
    status = c.import_status = {"running": True, "days": days, "samples": 0, "sources": {}, "started": time.time()}
    c.state["history_resume_full"] = full
    c.state["history_import"] = status
    if full:
        c.state["history_full_import"] = status
    await c.save()
    try:
        for device in [device_id] if device_id else list(c.data):
            for kind in ("measurements", "events"):
                result = status["sources"][f"{device}:{kind}"] = {"requested_days": days}
                windows = iter([days, *[d for d in (365, 30, 7, 1) if d < days]])
                requested = next(windows)
                best, upper = 0, None
                while True:
                    try:
                        payload = await (
                            c.client.history(device, requested) if kind == "measurements" else c.client.events(device, requested)
                        )
                        if (kind == "measurements" and not isinstance(payload, dict)) or (
                            kind == "events" and not isinstance(payload, list)
                        ):
                            raise SensiboError("Sensibo returned an incomplete history response")
                        count = await c.history.import_cloud(
                            device, payload if kind == "measurements" else {}, payload if kind == "events" else None
                        )
                        status["samples"] += count
                        best = requested
                        result.update(complete=True, imported_days=requested, limited=requested != days)
                        # Refine between a permitted and denied range, e.g. an
                        # account that permits 14 days rather than 7 or 30.
                        if full and upper is not None and upper - best > 1:
                            requested = (best + upper) // 2
                            continue
                        break
                    except AuthenticationError:
                        c.entry.async_start_reauth(c.hass)
                        raise
                    except RateLimited as error:
                        result["retry_at"] = time.time() + error.retry_after
                        await c.save()
                        c.async_update_listeners()
                        await asyncio.sleep(error.retry_after)
                    except FeatureUnavailable:
                        upper = requested
                        if best:
                            if full and upper - best > 1:
                                requested = (best + upper) // 2
                                continue
                            break
                        # Try smaller normal documented ranges using the same
                        # account permissions. Never change credentials/entitlements.
                        if (smaller := next(windows, None)) is not None:
                            result["limited"] = True
                            requested = smaller
                            continue
                        result.update(complete=False, error="History is unavailable for this account")
                        break
                    except SensiboError as error:
                        result.update(complete=False, error=str(error))
                        break
                await c.save()
            status.setdefault("archives", {})[device] = await c.history.summary(device)
            status.setdefault("recorder", {})[device] = await publish_statistics(c, device, full=True)
        errors = [r["error"] for r in status["sources"].values() if r.get("error")]
        if errors:
            status["error"] = "; ".join(dict.fromkeys(errors))
        else:
            c.state["history_initial_complete"] = True
        c.state["history_resume_full"] = False
        status["last_import"] = time.time()
        await c.history.prune()
    finally:
        status["running"] = False
        await c.save()
        c.async_update_listeners()
    return status
