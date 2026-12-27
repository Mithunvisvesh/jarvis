import platform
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

def _gpu_load():
    import GPUtil
    gpus = GPUtil.getGPUs()
    return gpus[0].load * 100 if gpus else None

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
