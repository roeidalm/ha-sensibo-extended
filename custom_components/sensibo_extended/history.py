"""Local, idempotent history. SQLite work always runs outside the event loop."""

from __future__ import annotations

import asyncio
import csv
import hashlib
import io
import json
import math
import sqlite3
import time
from pathlib import Path

from .const import HISTORY_METRICS
from .models import operational_state, timestamp


class HistoryStore:
    def __init__(self, path: str, retention_days: int = 365) -> None:
        self.path = path
        self.retention_days = retention_days
        self._lock = asyncio.Lock()

    async def _run(self, operation, *args):
        async with self._lock:
            return await asyncio.to_thread(operation, *args)

    async def initialize(self) -> None:
        await self._run(self._initialize)

    def _initialize(self) -> None:
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS measurements (
                    device TEXT NOT NULL, metric TEXT NOT NULL, ts REAL NOT NULL,
                    value REAL NOT NULL, source TEXT NOT NULL,
                    PRIMARY KEY(device,metric,ts));
                CREATE TABLE IF NOT EXISTS hourly (
                    device TEXT NOT NULL, metric TEXT NOT NULL, ts INTEGER NOT NULL,
                    total REAL NOT NULL, count INTEGER NOT NULL, min REAL NOT NULL, max REAL NOT NULL,
                    PRIMARY KEY(device,metric,ts));
                CREATE TABLE IF NOT EXISTS events (
                    device TEXT NOT NULL, uid TEXT NOT NULL, ts REAL NOT NULL,
                    kind TEXT NOT NULL, source TEXT NOT NULL, details TEXT NOT NULL,
                    PRIMARY KEY(device,uid));
                CREATE INDEX IF NOT EXISTS events_time ON events(device,ts);
                PRAGMA user_version=1;
            """)

    async def add_measurements(self, device: str, rows: list[tuple[str, float, float, str]]) -> int:
        return await self._run(self._add_measurements, device, rows)

    def _add_measurements(self, device, rows) -> int:
        hours = set()
        cutoff = time.time() - self.retention_days * 86400 if self.retention_days else -math.inf
        with sqlite3.connect(self.path) as db:
            before = db.total_changes
            for metric, ts, value, source in rows:
                if metric not in HISTORY_METRICS:
                    continue
                if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
                    continue
                if not isinstance(ts, (int, float)) or not math.isfinite(ts) or ts > time.time() + 300:
                    continue
                hour = int(ts // 3600) * 3600
                # Do not overwrite an old rollup with a partial re-import after raw retention.
                if (
                    ts < cutoff
                    and db.execute("SELECT 1 FROM hourly WHERE device=? AND metric=? AND ts=?", (device, metric, hour)).fetchone()
                ):
                    continue
                db.execute(
                    "INSERT INTO measurements VALUES(?,?,?,?,?) ON CONFLICT(device,metric,ts) DO UPDATE SET value=excluded.value WHERE measurements.value != excluded.value",
                    (device, metric, ts, value, source),
                )
                hours.add((metric, hour))
            inserted = db.total_changes - before
            for metric, hour in hours:
                totals = db.execute(
                    "SELECT SUM(value),COUNT(*),MIN(value),MAX(value) FROM measurements WHERE device=? AND metric=? AND ts>=? AND ts<?",
                    (device, metric, hour, hour + 3600),
                ).fetchone()
                db.execute("INSERT OR REPLACE INTO hourly VALUES(?,?,?,?,?,?,?)", (device, metric, hour, *totals))
        return inserted

    async def import_cloud(self, device: str, measurements: dict, events: list[dict] | None = None) -> int:
        rows = []
        for metric, values in measurements.items():
            if not isinstance(values, list):
                continue
            for sample in values:
                if not isinstance(sample, dict):
                    continue
                ts = timestamp(sample.get("time"))
                if ts is not None and sample.get("value") is not None:
                    rows.append((metric, ts, sample["value"], "sensibo"))
        count = await self.add_measurements(device, rows)
        for event in events or []:
            if not isinstance(event, dict):
                continue
            ts = timestamp(event.get("timestamp"))
            if ts is not None:
                details = event.get("details") or {}
                # Only operational details; no actor emails, names, IDs, or invitation URLs.
                safe = {
                    k: v
                    for k, v in details.items()
                    if k in {"acState", "reason", "remoteFlavor", "on", "mode", "targetTemperature"}
                }
                await self.add_event(
                    device,
                    str(event.get("eventKind", event.get("event_kind", "cloud"))),
                    "sensibo",
                    safe,
                    ts,
                    uid=hashlib.sha256(json.dumps(event, sort_keys=True, default=str).encode()).hexdigest(),
                )
        return count

    async def add_event(
        self, device: str, kind: str, source: str, details: dict, ts: float | None = None, uid: str | None = None
    ) -> None:
        ts = ts if ts is not None else time.time()
        if "acState" in details:
            details = {**details, "acState": operational_state(details["acState"])}
        text = json.dumps(details, ensure_ascii=False, sort_keys=True)
        uid = uid or hashlib.sha256(f"{kind}:{source}:{ts}:{text}".encode()).hexdigest()
        await self._run(self._event, device, uid, ts, kind, source, text)

    def _event(self, *row) -> None:
        with sqlite3.connect(self.path) as db:
            db.execute("INSERT OR IGNORE INTO events VALUES(?,?,?,?,?,?)", row)

    async def query(
        self, device: str, start: float, end: float, metric: str | None = None, resolution: str = "auto", limit: int = 10000
    ) -> dict:
        return await self._run(self._query, device, start, end, metric, resolution, min(limit, 20000))

    def _query(self, device, start, end, metric, resolution, limit) -> dict:
        raw = resolution == "raw" or (resolution == "auto" and end - start <= 7 * 86400)
        where, params = "device=? AND ts>=? AND ts<?", [device, start, end]
        if metric:
            where += " AND metric=?"
            params.append(metric)
        with sqlite3.connect(self.path) as db:
            db.row_factory = sqlite3.Row
            if raw:
                rows = db.execute(
                    "SELECT metric,ts,value,source FROM measurements WHERE " + where + " ORDER BY ts LIMIT ?",
                    (*params, limit + 1),
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT metric,ts,CASE WHEN metric IN ('runtime_hours','energy_kwh','measured_energy_kwh') THEN max ELSE total/count END AS value,min,max,count,'hourly' AS source FROM hourly WHERE "
                    + where
                    + " ORDER BY ts LIMIT ?",
                    (*params, limit + 1),
                ).fetchall()
            events = db.execute(
                "SELECT ts,kind,source,details FROM events WHERE device=? AND ts>=? AND ts<? ORDER BY ts DESC LIMIT 501",
                (device, start, end),
            ).fetchall()
        return {
            "resolution": "raw" if raw else "hourly",
            "truncated": len(rows) > limit,
            "measurements": [dict(r) for r in rows[:limit]],
            "events": [{**dict(r), "details": json.loads(r["details"])} for r in events[:500]],
            "events_truncated": len(events) > 500,
        }

    async def export_csv(self, device: str, start: float, end: float, metric: str | None = None) -> str:
        data = await self.query(device, start, end, metric, "auto", 20000)
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["timestamp_utc", "metric", "value", "source"])
        from datetime import UTC, datetime

        for row in data["measurements"]:
            # Sensor metric names come from the fixed ingestion allowlist.
            writer.writerow([datetime.fromtimestamp(row["ts"], UTC).isoformat(), row["metric"], row["value"], row["source"]])
        return output.getvalue()

    async def prune(self) -> None:
        await self._run(self._prune)

    def _prune(self) -> None:
        if not self.retention_days:
            return
        cutoff = time.time() - self.retention_days * 86400
        with sqlite3.connect(self.path) as db:
            db.execute("DELETE FROM measurements WHERE ts<?", (cutoff,))
            db.execute("DELETE FROM events WHERE ts<?", (cutoff,))

    async def summary(self, device: str) -> dict:
        return await self._run(self._summary, device)

    def _summary(self, device):
        with sqlite3.connect(self.path) as db:
            samples, first, last = db.execute(
                "SELECT COUNT(*),MIN(ts),MAX(ts) FROM measurements WHERE device=?", (device,)
            ).fetchone()
            events, first_event, last_event = db.execute(
                "SELECT COUNT(*),MIN(ts),MAX(ts) FROM events WHERE device=?", (device,)
            ).fetchone()
        return {
            "samples": samples,
            "first_sample": first,
            "last_sample": last,
            "events": events,
            "first_event": first_event,
            "last_event": last_event,
            "retention_days": self.retention_days,
        }

    async def statistics(self, device: str, start: float, end: float) -> list[dict]:
        return await self._run(self._statistics, device, start, end)

    def _statistics(self, device, start, end):
        with sqlite3.connect(self.path) as db:
            db.row_factory = sqlite3.Row
            return [
                dict(row)
                for row in db.execute(
                    "SELECT metric,ts,total/count AS mean,min,max,count FROM hourly WHERE device=? AND ts>=? AND ts<? ORDER BY ts",
                    (device, start, end),
                )
            ]
