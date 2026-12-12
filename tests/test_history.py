"""Real SQLite tests: deduplication, gaps, bounded queries and retained rollups."""

import time

from custom_components.sensibo_extended.history import HistoryStore


async def test_reimport_deduplicates_and_updates_hourly(tmp_path):
    store = HistoryStore(str(tmp_path / "history.db"))
    await store.initialize()
    ts = int(time.time() // 3600) * 3600
    measurements = {
        "temperature": [{"time": ts, "value": 20}, {"time": ts + 60, "value": 24}],
        "co2": [{"time": ts, "value": None}],
    }
    await store.import_cloud("one", measurements)
    await store.import_cloud("one", measurements)
    raw = await store.query("one", ts, ts + 3600, resolution="raw")
    assert len(raw["measurements"]) == 2
    hourly = await store.query("one", ts, ts + 3600, resolution="hourly")
    assert hourly["measurements"][0]["value"] == 22
    assert hourly["measurements"][0]["count"] == 2
    assert not any(r["metric"] == "co2" for r in raw["measurements"])


async def test_nan_and_future_values_are_not_zero(tmp_path):
    store = HistoryStore(str(tmp_path / "history.db"))
    await store.initialize()
    now = time.time()
    await store.add_measurements(
        "one",
        [("temperature", now, float("nan"), "local"), ("temperature", now + 10000, 25, "local"), ("humidity", now, 0, "sensibo")],
    )
    result = await store.query("one", now - 1, now + 100)
    assert [(r["metric"], r["value"]) for r in result["measurements"]] == [("humidity", 0)]


async def test_prune_retains_hourly_and_does_not_replace_it_with_partial_old_import(tmp_path):
    store = HistoryStore(str(tmp_path / "history.db"), retention_days=365)
    await store.initialize()
    ts = int((time.time() - 20 * 86400) // 3600) * 3600
    await store.add_measurements("one", [("temperature", ts, 20, "sensibo"), ("temperature", ts + 60, 24, "sensibo")])
    store.retention_days = 7
    await store.prune()
    assert not (await store.query("one", ts, ts + 3600, resolution="raw"))["measurements"]
    await store.add_measurements("one", [("temperature", ts, 20, "sensibo")])
    row = (await store.query("one", ts, ts + 3600, resolution="hourly"))["measurements"][0]
    assert row["value"] == 22 and row["count"] == 2


async def test_events_are_idempotent_and_private_actor_data_not_stored(tmp_path):
    store = HistoryStore(str(tmp_path / "history.db"))
    await store.initialize()
    ts = time.time()
    event = {
        "timestamp": ts,
        "eventKind": 1000000,
        "details": {"user": {"email": "private@example.invalid"}, "acState": {"on": True}, "reason": "UserAction"},
    }
    await store.import_cloud("one", {}, [event, event])
    result = await store.query("one", ts - 1, ts + 1)
    assert len(result["events"]) == 1
    assert "user" not in result["events"][0]["details"]


async def test_separate_devices_csv_and_limit(tmp_path):
    store = HistoryStore(str(tmp_path / "history.db"))
    await store.initialize()
    ts = time.time()
    await store.add_measurements("one", [("temperature", ts, 23, "sensibo"), ("temperature", ts - 1, 22, "sensibo")])
    await store.add_measurements("two", [("temperature", ts, 99, "sensibo")])
    result = await store.query("one", ts - 2, ts + 1, limit=1)
    assert result["truncated"] and len(result["measurements"]) == 1
    exported = await store.export_csv("one", ts - 2, ts + 1)
    import csv
    import io

    rows = list(csv.DictReader(io.StringIO(exported)))
    assert {float(row["value"]) for row in rows} == {22.0, 23.0}
    assert all(row["timestamp_utc"] for row in rows)


async def test_zero_retention_preserves_old_raw_and_event_records(tmp_path):
    store = HistoryStore(str(tmp_path / "history.db"), retention_days=0)
    await store.initialize()
    old = time.time() - 5 * 365 * 86400
    await store.add_measurements("one", [("humidity", old, 0, "sensibo")])
    await store.add_event("one", "command", "sensibo", {"acState": {"on": False}}, old)
    await store.prune()
    result = await store.query("one", old - 1, old + 1, resolution="raw")
    assert result["measurements"][0]["value"] == 0
    assert len(result["events"]) == 1
