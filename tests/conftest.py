"""Offline fixtures. No tests use a real account or send real IR commands."""

import copy
import time

import pytest


@pytest.fixture
def device():
    return copy.deepcopy(
        {
            "id": "example-device",
            "productModel": "airq",
            "room": {"name": "Study"},
            "connectionStatus": {"isAlive": True},
            "measurements": {"time": {"time": time.time()}, "temperature": 24.5, "humidity": 45, "co2": 500, "tvoc": 23},
            "acState": {"on": False, "mode": "cool", "targetTemperature": 24, "temperatureUnit": "C", "fanLevel": "auto"},
            "remoteFlavor": "Example Profile",
            "firmwareVersion": "TEST1",
            "filtersCleaning": {
                "acOnSecondsSinceLastFiltersClean": 36000,
                "filtersCleanSecondsThreshold": 1080000,
                "shouldCleanFilters": False,
            },
            "remoteCapabilities": {
                "modes": {
                    mode: {
                        "temperatures": {
                            "C": {"values": list(range(16, 31))},
                            "F": {"values": [61, 63, 65, 68, 72, 75, 79, 82, 86]},
                        },
                        "fanLevels": ["low", "auto"],
                        "swing": ["stopped", "rangeFull"],
                    }
                    for mode in ["cool", "heat", "fan", "dry", "auto"]
                }
            },
        }
    )
