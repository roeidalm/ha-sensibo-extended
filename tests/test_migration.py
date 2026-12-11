"""Registry transfer preserves entity IDs, device IDs and registry IDs."""

import copy

import pytest

from scripts.migrate_official import plan_migration


def fixtures():
    entries = {
        "data": {
            "entries": [
                {"entry_id": "old", "domain": "sensibo", "data": {"api_key": "example"}, "unique_id": "example"},
                {"entry_id": "new", "domain": "sensibo_extended", "data": {"api_key": "example"}, "options": {"read_only": True}},
            ]
        }
    }
    old = {
        "entity_id": "climate.study",
        "unique_id": "example-device",
        "id": "registry-id",
        "device_id": "same-device",
        "platform": "sensibo",
        "config_entry_id": "old",
    }
    new = {
        **old,
        "entity_id": "climate.study_2",
        "id": "new-registry-id",
        "platform": "sensibo_extended",
        "config_entry_id": "new",
    }
    registry = {"data": {"entities": [old, new]}}
    devices = {"data": {"devices": [{"id": "same-device", "config_entries": ["old"]}]}}
    return entries, registry, devices


def test_exact_identifiers_preserved_and_original_data_not_mutated():
    data = fixtures()
    before = copy.deepcopy(data)
    entries, registry, devices, result = plan_migration(*data, "old", "new")
    assert data == before
    assert len(registry["data"]["entities"]) == 1
    entity = registry["data"]["entities"][0]
    assert entity["id"] == "registry-id" and entity["entity_id"] == "climate.study" and entity["device_id"] == "same-device"
    assert entity["platform"] == "sensibo_extended" and entity["config_entry_id"] == "new"
    assert entries["data"]["entries"][0]["disabled_by"] == "user"
    assert entries["data"]["entries"][1]["options"]["read_only"] is False
    assert devices["data"]["devices"][0]["config_entries"] == ["old", "new"]
    assert result["preserved_entities"] == 1


def test_migration_refuses_missing_target_entity():
    entries, registry, devices = fixtures()
    registry["data"]["entities"].pop()
    with pytest.raises(ValueError, match="does not support"):
        plan_migration(entries, registry, devices, "old", "new")


def test_migration_refuses_different_account():
    entries, registry, devices = fixtures()
    entries["data"]["entries"][1]["data"]["api_key"] = "other-account"
    with pytest.raises(ValueError, match="same account"):
        plan_migration(entries, registry, devices, "old", "new")
