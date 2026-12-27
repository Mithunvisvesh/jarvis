import sys
from types import SimpleNamespace

import pytest

from tools import telemetry_server
from tools.telemetry_server import get_system_stats

KEYS = ["cpuLoad", "ramLoad", "diskLoad", "gpuLoad", "temperature"]


def _fake_gpus(monkeypatch, gpus):
    monkeypatch.setitem(sys.modules, "GPUtil", SimpleNamespace(getGPUs=lambda: gpus))


def test_get_system_stats():
    """Verifies the structure, and that loads are percentages or None."""
    stats = get_system_stats()
    assert list(stats) == KEYS
    for key in ("cpuLoad", "ramLoad", "diskLoad"):
        assert isinstance(stats[key], int) and 0 <= stats[key] <= 100
    assert stats["gpuLoad"] is None or 0 <= stats["gpuLoad"] <= 100


@pytest.mark.parametrize("gpus, expected", [([], None), ([SimpleNamespace(load=0.37)], 37), ([SimpleNamespace(load=0)], 0)])
def test_gpu_is_real_or_missing(monkeypatch, gpus, expected):
    _fake_gpus(monkeypatch, gpus)
    assert get_system_stats()["gpuLoad"] == expected


def test_a_failed_reading_is_missing_not_zero(monkeypatch):
    def fail(*args, **kwargs):
        raise OSError("no sensor")

    monkeypatch.setattr(telemetry_server.psutil, "cpu_percent", fail)
    assert get_system_stats()["cpuLoad"] is None


def test_temperature_is_real_or_missing(monkeypatch):
    monkeypatch.setattr(telemetry_server.psutil, "sensors_temperatures",
                        lambda: {"coretemp": [SimpleNamespace(current=51.8)]}, raising=False)
    assert get_system_stats()["temperature"] == 51
    monkeypatch.setattr(telemetry_server.psutil, "sensors_temperatures", lambda: {}, raising=False)
    assert get_system_stats()["temperature"] is None
