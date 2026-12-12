"""Backend authorization and input validation, independent of hidden frontend controls."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from custom_components.sensibo_extended.websocket import time_range, ws_request


@pytest.mark.parametrize(
    "operation",
    [
        "remote_apply",
        "remote_test",
        "rule_save",
        "settings",
        "assist",
        "reset_filter",
        "alert_settings",
        "alert_options",
        "test_alert",
    ],
)
async def test_non_admin_cannot_manage_through_websocket(operation):
    from custom_components.sensibo_extended import websocket

    connection = SimpleNamespace(
        user=SimpleNamespace(is_admin=False, is_active=True),
        send_error=lambda *args: errors.append(args),
        send_result=lambda *args: None,
    )
    errors = []
    hass = SimpleNamespace(data={"sensibo_extended": {"example-entry": SimpleNamespace(data={"example-device": {}})}})
    from unittest.mock import patch

    with patch.object(websocket, "allowed", return_value=True), patch.object(websocket, "dispatch", AsyncMock()) as dispatch:
        await ws_request.__wrapped__(
            hass,
            connection,
            {"id": 1, "entry_id": "example-entry", "operation": operation, "device_id": "example-device", "data": {}},
        )
        dispatch.assert_not_awaited()
    assert errors[0][1] == "unauthorized"


def test_history_rejects_infinite_or_reversed_time_range():
    for data in ({"start": float("nan"), "end": 100}, {"start": 100, "end": 90}, {"start": 0, "end": 400 * 86400}):
        with pytest.raises(ValueError):
            time_range(data)
