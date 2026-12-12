from custom_components.sensibo_extended.assist import local_answer
from custom_components.sensibo_extended.models import public_device


def test_factual_fallback_labels_source_and_never_proposes_actions(device):
    device["measurements"]["humidity"] = None
    answer = local_answer(public_device(device), "What is the current temperature and humidity?", "en")
    assert answer["response"]["data"]["source"] == "sensibo_extended_local"
    assert "24.5" in answer["response"]["speech"]["plain"]["speech"]
    assert "unavailable" in answer["response"]["speech"]["plain"]["speech"]
    assert local_answer(public_device(device), "Turn the AC off", "en") is None
