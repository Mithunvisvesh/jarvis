import platform
import subprocess
import psutil
import logging

logger = logging.getLogger(__name__)

def _read(name: str, reader) -> int | None:
    """Returns a whole number, or None when this computer can't report it."""
    try:
        value = reader()
        return None if value is None else int(value)
    except Exception as e:
        logger.info(f"No {name} reading: {e}")
        return None

def _nvidia_load():
    """The load of the first NVIDIA card, from the tool that comes with its driver."""
    done = subprocess.run(
        ["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=3, check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return float(done.stdout.splitlines()[0])

def _gpu_load():
    if platform.system() == "Windows":
        try:
            from tools.windows_gpu import gpu_load
            load = gpu_load()
            if load is not None:
                return load
        except Exception as e:
            logger.info(f"No GPU counters: {e}")
    return _nvidia_load()

def _temperature():
    # psutil has no temperature sensors on Windows and macOS
    sensors = psutil.sensors_temperatures() if hasattr(psutil, "sensors_temperatures") else {}
    for name in ("coretemp", "k10temp", "cpu_thermal"):
        if sensors.get(name):
            return sensors[name][0].current
    return None

def get_system_stats() -> dict:
    """Gathers CPU, RAM, disk and GPU load (percent) and CPU temperature (Celsius) locally.

    A value is None when this computer can't report it. Nothing is made up.
    """
    disk_path = "C:\\" if platform.system() == "Windows" else "/"
    return {
        # The short interval gives a real reading on the first call
        "cpuLoad": _read("CPU", lambda: psutil.cpu_percent(interval=0.05)),
        "ramLoad": _read("RAM", lambda: psutil.virtual_memory().percent),
        "diskLoad": _read("disk", lambda: psutil.disk_usage(disk_path).percent),
        "gpuLoad": _read("GPU", _gpu_load),
        "temperature": _read("temperature", _temperature)
    }
