"""Independent cloud sources, rate limits and idempotent local/Recorder imports."""

import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from custom_components.sensibo_extended.api import FeatureUnavailable, RateLimited, SensiboError
from custom_components.sensibo_extended.backfill import import_history
from custom_components.sensibo_extended.history import HistoryStore
from custom_components.sensibo_extended.statistics import publish_statistics


async def coordinator(tmp_path, device):
    store = HistoryStore(str(tmp_path / "archive.sqlite3"), retention_days=0)
    await store.initialize()
    return SimpleNamespace(
        history=store,
        data={device["id"]: device},
        state={},
        import_status={},
        save=AsyncMock(),
        client=SimpleNamespace(history=AsyncMock(), events=AsyncMock()),
        hass=SimpleNamespace(data={}),
        async_update_listeners=Mock(),
        entry=SimpleNamespace(async_start_reauth=Mock()),
    )


async def test_full_import_falls_back_without_losing_authorized_events(tmp_path, device):
    c = await coordinator(tmp_path, device)
    now = time.time()

    async def allowed_history(device_id, days):
        if days > 1:
            raise FeatureUnavailable("Not available")
        return {"temperature": [{"time": now, "value": 25}]}

    c.client.history.side_effect = allowed_history
    c.client.events.return_value = [
        {"timestamp": now - 400 * 86400, "event_kind": "state_changed", "details": {"acState": {"on": True}}}
    ]
    for _ in range(2):
        result = await import_history(c, full=True)
        assert result["sources"][device["id"] + ":measurements"]["limited"]
        assert result["sources"][device["id"] + ":events"]["imported_days"] == 7300
    summary = await c.history.summary(device["id"])
    assert summary["samples"] == 1 and summary["events"] == 1
    await c.history.prune()
    assert (await c.history.summary(device["id"]))["events"] == 1


async def test_measurement_failure_does_not_prevent_event_import(tmp_path, device):
    c = await coordinator(tmp_path, device)
    c.client.history.side_effect = SensiboError("Unavailable")
    c.client.events.return_value = [{"timestamp": time.time(), "event_kind": "cloud", "details": {}}]
    result = await import_history(c)
    assert result["error"] == "Unavailable"
    assert result["archives"][device["id"]]["events"] == 1
    assert not result["running"]


async def test_rate_limit_retries_reads_after_server_delay(tmp_path, device, monkeypatch):
    c = await coordinator(tmp_path, device)
    c.client.history.side_effect = [RateLimited(8), {}]
    c.client.events.return_value = []
    sleep = AsyncMock()
    monkeypatch.setattr("custom_components.sensibo_extended.backfill.asyncio.sleep", sleep)
    await import_history(c)
    sleep.assert_awaited_once_with(8)
    assert c.client.history.await_count == 2


async def test_recorder_completed_utc_hours_only_no_fabricated_missing_samples(tmp_path, device, monkeypatch):
    c = await coordinator(tmp_path, device)
    hour = int(time.time() // 3600) * 3600
    await c.history.add_measurements(
        device["id"],
        [
            ("temperature", hour - 3600, 20, "sensibo"),
            ("temperature", hour - 3540, 24, "sensibo"),
            ("temperature", hour + 1, 26, "sensibo"),
        ],
    )
    c.hass.data["recorder"] = object()
    imported = Mock()
    recorder = SimpleNamespace(async_block_till_done=AsyncMock())
    monkeypatch.setattr("custom_components.sensibo_extended.statistics.async_add_external_statistics", imported)
    monkeypatch.setattr("custom_components.sensibo_extended.statistics.get_instance", lambda hass: recorder)
    result = await publish_statistics(c, device["id"], full=True)
    assert result["series"] == 1
    metadata, values = imported.call_args.args[1:]
    assert metadata["statistic_id"].startswith("sensibo_extended:")
    assert metadata["unit_class"] == "temperature"
    assert len(values) == 1 and values[0]["mean"] == 22
    assert values[0]["start"].timestamp() == hour - 3600
    recorder.async_block_till_done.assert_awaited_once()


async def test_full_import_finds_allowed_window_between_common_ranges(tmp_path, device):
    c = await coordinator(tmp_path, device)
    c.client.history.return_value = {}

    async def events(device_id, days):
        if days > 14:
            raise FeatureUnavailable("Window not available")
        return []

    c.client.events.side_effect = events
    result = await import_history(c, full=True)
    assert result["sources"][device["id"] + ":events"]["imported_days"] == 14
    assert c.state["history_full_import"] == result
