#!/usr/bin/env python3
"""Explicit live read-only compatibility check. Credentials come from stdin, never argv."""

import asyncio
import json
import sys
import tempfile
from pathlib import Path

import aiohttp

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from custom_components.sensibo_extended.api import SensiboClient
from custom_components.sensibo_extended.history import HistoryStore


async def main():
    credentials = json.loads(sys.stdin.read())
    async with aiohttp.ClientSession() as session:
        client = SensiboClient(session, credentials.get("api_key", ""), credentials.get("cookies"))
        client.read_only = True
        devices = await client.devices()
        catalog = await client.catalog()
        results = []
        for device in devices:
            alternatives = await client.remote_alternatives(device["id"])
            history = await client.history(device["id"], 1)
            events = await client.events(device["id"], 1)
            with tempfile.TemporaryDirectory(prefix="sensibo-readonly-") as tmp:
                store = HistoryStore(str(Path(tmp) / "history.db"))
                await store.initialize()
                inserted = await store.import_cloud(device["id"], history, events)
                repeated = await store.import_cloud(device["id"], history, events)
            results.append(
                {
                    "model": device.get("productModel"),
                    "remote_profile_present": bool(device.get("remoteFlavor")),
                    "alternatives": len(alternatives),
                    "measurements": list(history),
                    "imported_samples": inserted,
                    "reimport_changes": repeated,
                    "events": len(events),
                    "filter_usage_available": bool(
                        (device.get("filtersCleaning") or {}).get("acOnSecondsSinceLastFiltersClean") is not None
                    ),
                }
            )
        event_name = None
        async with asyncio.timeout(20):
            async for event, _body in client.stream():
                event_name = event
                break
        print(
            json.dumps(
                {"devices": results, "brands": len(catalog.get("brands", {})), "stream_first_event": event_name, "writes": 0}
            )
        )


if __name__ == "__main__":
    asyncio.run(main())
