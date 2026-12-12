"""Only actual control-state changes cancel a pending local sequence."""

import copy
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from custom_components.sensibo_extended.coordinator import SensiboCoordinator
from custom_components.sensibo_extended.rules import RuleEngine


async def test_server_timestamp_update_does_not_count_as_manual_override(device):
    device["acState"]["timestamp"] = {"time": 1700000000, "secondsAgo": 30}
    engine = RuleEngine()
    engine.manual = Mock(wraps=engine.manual)
    coordinator = SimpleNamespace(
        data={device["id"]: copy.deepcopy(device)},
        _expected={},
        rules=engine,
        history=SimpleNamespace(add_event=AsyncMock(), add_measurements=AsyncMock()),
        state={},
        store=SimpleNamespace(async_delay_save=Mock()),
    )
    device["acState"]["timestamp"]["secondsAgo"] = 60
    await SensiboCoordinator.ingest(coordinator, {device["id"]: device})
    engine.manual.assert_not_called()
    coordinator.history.add_event.assert_not_awaited()
    device["acState"]["fanLevel"] = "low"
    await SensiboCoordinator.ingest(coordinator, {device["id"]: device})
    engine.manual.assert_called_once_with(device["id"])
    assert "timestamp" not in coordinator.history.add_event.call_args.args[3]["acState"]
