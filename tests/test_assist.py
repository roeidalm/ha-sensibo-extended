from custom_components.sensibo_extended.assist import local_answer
from custom_components.sensibo_extended.models import public_device


def test_factual_fallback_labels_source_and_never_proposes_actions(device):
    device["measurements"]["humidity"] = None
    answer = local_answer(public_device(device), "What is the current temperature and humidity?", "en")
    assert answer["response"]["data"]["source"] == "sensibo_extended_local"
    assert "24.5" in answer["response"]["speech"]["plain"]["speech"]
    assert "unavailable" in answer["response"]["speech"]["plain"]["speech"]
    assert local_answer(public_device(device), "Turn the AC off", "en") is None


async def test_builtin_factual_question_does_not_send_prompt_to_control_agent(device):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from custom_components.sensibo_extended.websocket import dispatch

    c = SimpleNamespace(
        client=SimpleNamespace(read_only=False),
        data={device["id"]: device},
        state={"devices": {}},
        snapshot=lambda: {"devices": [public_device(device)]},
    )
    service = AsyncMock()
    result = await dispatch(
        SimpleNamespace(services=SimpleNamespace(async_call=service)),
        c,
        "assist",
        device["id"],
        {"question": "What is the temperature?", "language": "en"},
    )
    assert result["response"]["response_type"] == "query_answer"
    service.assert_not_awaited()
