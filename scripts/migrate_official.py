#!/usr/bin/env python3
"""Offline, reversible registry transfer. Dry-run by default; never operates an AC.

Stop Home Assistant before --apply. Keep the printed private backup directory.
The original entity IDs and registry IDs are preserved, including their history.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path

DOMAIN = "sensibo_extended"


def plan_migration(entries: dict, registry: dict, devices: dict, source: str, target: str) -> tuple[dict, dict, dict, dict]:
    entries, registry, devices = copy.deepcopy(entries), copy.deepcopy(registry), copy.deepcopy(devices)
    source_entry = next(e for e in entries["data"]["entries"] if e["entry_id"] == source)
    target_entry = next(e for e in entries["data"]["entries"] if e["entry_id"] == target)
    if source_entry["domain"] != "sensibo" or target_entry["domain"] != DOMAIN:
        raise ValueError("Choose an official Sensibo source and a Sensibo Extended target")
    source_key = source_entry.get("data", {}).get("api_key")
    target_key = target_entry.get("data", {}).get("api_key")
    if not (source_key and source_key == target_key) and source_entry.get("unique_id") != target_entry.get("unique_id"):
        raise ValueError("The two connections must belong to the same account")
    old = [e for e in registry["data"]["entities"] if e.get("config_entry_id") == source]
    new = [e for e in registry["data"]["entities"] if e.get("config_entry_id") == target]
    if not old:
        raise ValueError("The source has no entities to transfer")
    supported = {(e["entity_id"].split(".")[0], e["unique_id"]) for e in new}
    missing = [e["entity_id"] for e in old if (e["entity_id"].split(".")[0], e["unique_id"]) not in supported]
    if missing:
        raise ValueError("Target does not support all existing entities: " + ", ".join(missing))
    new_by_key = {(e["entity_id"].split(".")[0], e["unique_id"]): e for e in new}
    device_remap = {}
    for entity in old:
        previous_id = entity.get("device_id")
        replacement_id = new_by_key[(entity["entity_id"].split(".")[0], entity["unique_id"])].get("device_id")
        if previous_id and replacement_id and previous_id != replacement_id:
            if replacement_id in device_remap and device_remap[replacement_id] != previous_id:
                raise ValueError("A target device matches more than one original device")
            device_remap[replacement_id] = previous_id
    old_keys = {(e["entity_id"].split(".")[0], e["unique_id"]) for e in old}
    kept = [
        e
        for e in registry["data"]["entities"]
        if not (e.get("config_entry_id") == target and (e["entity_id"].split(".")[0], e["unique_id"]) in old_keys)
    ]
    for entity in kept:
        if entity.get("config_entry_id") == source:
            entity.update(platform=DOMAIN, config_entry_id=target)
        if entity.get("device_id") in device_remap:
            entity["device_id"] = device_remap[entity["device_id"]]
    registry["data"]["entities"] = kept
    source_entry["disabled_by"] = "user"
    target_entry.setdefault("options", {})["read_only"] = False
    source_device_ids = {e.get("device_id") for e in old}
    by_id = {d["id"]: d for d in devices["data"]["devices"]}
    for duplicate_id, original_id in device_remap.items():
        original, duplicate = by_id[original_id], by_id[duplicate_id]
        if original.get("composite_device_id") or duplicate.get("composite_device_id"):
            raise ValueError("Composite devices require a separate migration review")
        for key in ("identifiers", "connections"):
            original[key] = [
                list(value) for value in dict.fromkeys(tuple(v) for v in original.get(key, []) + duplicate.get(key, []))
            ]
    for device in devices["data"]["devices"]:
        if device["id"] in source_device_ids:
            if "config_entry_id" in device:
                # HA 2026.12 devices belong to one config entry; preserve the old ID.
                device["config_entry_id"] = target
                device["config_subentry_id"] = None
                device["primary_config_entry"] = target
            else:
                device["config_entries"] = list(dict.fromkeys([*device.get("config_entries", []), target]))
        if device.get("via_device_id") in device_remap:
            device["via_device_id"] = device_remap[device["via_device_id"]]
    devices["data"]["devices"] = [d for d in devices["data"]["devices"] if d["id"] not in device_remap]
    return entries, registry, devices, {"preserved_entities": len(old), "preserved_devices": len(source_device_ids - {None})}


def atomic_json(path: Path, value: dict) -> None:
    temporary = path.with_name(path.name + ".sensibo-tmp")
    with temporary.open("w") as file:
        os.chmod(temporary, 0o600)
        json.dump(value, file, ensure_ascii=False, indent=2)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporary, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config-dir", type=Path, required=True)
    parser.add_argument("--source-entry", required=True)
    parser.add_argument("--target-entry", required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--home-assistant-stopped", action="store_true")
    args = parser.parse_args()
    paths = [
        args.config_dir / ".storage" / name for name in ("core.config_entries", "core.entity_registry", "core.device_registry")
    ]
    planned = plan_migration(*(json.loads(p.read_text()) for p in paths), args.source_entry, args.target_entry)
    print(json.dumps({"mode": "apply" if args.apply else "preview", **planned[3]}))
    if not args.apply:
        return
    if not args.home_assistant_stopped:
        parser.error("Stop Home Assistant and supply --home-assistant-stopped")
    backup = args.config_dir / DOMAIN / "backups" / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    backup.mkdir(parents=True, mode=0o700, exist_ok=False)
    for path in paths:
        shutil.copy2(path, backup / path.name)
        os.chmod(backup / path.name, 0o600)
    automation = args.config_dir / "automations.yaml"
    if automation.exists():
        shutil.copy2(automation, backup / "automations.yaml")
        os.chmod(backup / "automations.yaml", 0o600)
    try:
        for path, value in zip(paths, planned[:3], strict=True):
            atomic_json(path, value)
    except BaseException:
        for path in paths:
            shutil.copy2(backup / path.name, path)
        raise
    print("Private rollback backup: " + str(backup))
    print("Entity IDs are unchanged. Review any sensibo.* service actions before restarting.")


if __name__ == "__main__":
    main()
