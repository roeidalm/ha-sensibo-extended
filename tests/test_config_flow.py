"""Check the observation guard is installed before any coordinator starts."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from custom_components.sensibo_extended.config_flow import SensiboExtendedFlow, SensiboOptionsFlow


async def test_reusing_connection_creates_read_only_entry():
    flow = SensiboExtendedFlow()
    flow.hass = SimpleNamespace(
        config_entries=SimpleNamespace(
            async_entries=lambda domain: [SimpleNamespace(entry_id="existing", title="Existing")],
            async_get_entry=lambda entry_id: SimpleNamespace(entry_id="existing", data={"api_key": "offline-key"}),
        )
    )
    with patch.object(flow, "_finish", AsyncMock(return_value={})) as finish:
        await flow.async_step_existing({"entry_id": "existing"})
        assert finish.call_args.args[3] == {"read_only": True}
        assert finish.call_args.args[0] == {"api_key": "offline-key", "source_entry_id": "existing"}


async def test_changing_retention_keeps_observation_guard():
    flow = SensiboOptionsFlow()
    flow.handler = "example-entry"
    flow.hass = SimpleNamespace(
        config_entries=SimpleNamespace(
            async_get_known_entry=lambda entry_id: SimpleNamespace(options={"read_only": True, "retention_days": 365})
        )
    )
    with patch.object(flow, "async_create_entry", return_value={}) as create:
        await flow.async_step_init({"retention_days": 30})
    assert create.call_args.kwargs["data"] == {"read_only": True, "retention_days": 30}
