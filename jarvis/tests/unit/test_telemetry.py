import platform
import subprocess
from types import SimpleNamespace

import pytest

from tools import telemetry_server, windows_gpu
from tools.telemetry_server import get_system_stats

KEYS = ["cpuLoad", "ramLoad", "diskLoad", "gpuLoad", "temperature"]


def _fake(monkeypatch, system, counters=None, nvidia=None):
    """Counters are (name, percent) pairs, nvidia is what nvidia-smi prints. None means that it isn't there."""
    def read():
        if counters is None:
            raise OSError("no counters")
        return counters

    def run(command, **kwargs):
        if nvidia is None:
            raise FileNotFoundError(command[0])
        return subprocess.CompletedProcess(command, 0, stdout=nvidia)

    monkeypatch.setattr(telemetry_server.platform, "system", lambda: system)
    monkeypatch.setattr(windows_gpu, "read_samples", read)
    monkeypatch.setattr(telemetry_server.subprocess, "run", run)


def test_get_system_stats():
    """Verifies the structure, and that loads are percentages or None."""
    stats = get_system_stats()
    assert list(stats) == KEYS
    for key in ("cpuLoad", "ramLoad", "diskLoad"):
        assert isinstance(stats[key], int) and 0 <= stats[key] <= 100
    assert stats["gpuLoad"] is None or 0 <= stats["gpuLoad"] <= 100


ENGINE = "luid_0x0_0xA_phys_0_eng_0_engtype_3D"
VIDEO = "luid_0x0_0xA_phys_0_eng_1_engtype_VideoDecode"


@pytest.mark.parametrize("counters, nvidia, expected", [
    ([(f"pid_1_{ENGINE}", 20.5), (f"pid_22_{ENGINE}", 10), (f"pid_1_{VIDEO}", 25)], "99", 30),  # programs add up, engines don't
    ([(f"pid_1_{ENGINE}", 0.0)], "99", 0),
    ([(f"pid_1_{ENGINE}", 80), (f"pid_2_{ENGINE}", 40)], None, 100),
    ([], "37\n5\n", 37),
    (None, "37\n", 37),
    (None, None, None),
])
def test_gpu_on_windows(monkeypatch, counters, nvidia, expected):
    _fake(monkeypatch, "Windows", counters, nvidia)
    assert telemetry_server._read("GPU", telemetry_server._gpu_load) == expected


@pytest.mark.parametrize("nvidia, expected", [("37\n", 37), ("0\n", 0), ("[N/A]\n", None), ("", None), (None, None)])
def test_gpu_elsewhere(monkeypatch, nvidia, expected):
    _fake(monkeypatch, "Linux", [(f"pid_1_{ENGINE}", 50)], nvidia)
    assert telemetry_server._read("GPU", telemetry_server._gpu_load) == expected


@pytest.mark.skipif(platform.system() != "Windows", reason="Windows counters")
def test_the_windows_counters_can_be_read():
    # A computer without a graphics card has no such counters
    try:
        samples = windows_gpu.read_samples()
    except OSError:
        pytest.skip("no GPU counters here")
    assert all(name.startswith("pid_") and value >= 0 for name, value in samples)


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
