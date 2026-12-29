"""Graphics card load on Windows, from the same counters as the Task Manager. Works for Intel, AMD and NVIDIA."""
import ctypes
import re
import time
from collections import defaultdict
from ctypes import wintypes

COUNTER = r"\GPU Engine(*)\Utilization Percentage"
SAMPLE_SECONDS = 0.25  # the load is measured between two looks at the counters

_DOUBLE = 0x200
_MORE_DATA = 0x800007D2
_VALID = (0, 1)  # valid data, new data


class _Value(ctypes.Structure):
    _fields_ = [("status", wintypes.DWORD), ("value", ctypes.c_double)]


class _Item(ctypes.Structure):
    _fields_ = [("name", wintypes.LPWSTR), ("value", _Value)]


def busiest_engine(samples) -> float | None:
    """Adds up what all programs use of each engine (3D, video, copy...) and returns the busiest one."""
    engines = defaultdict(float)
    for name, value in samples:
        engines[re.sub(r"^pid_\d+_", "", name)] += value
    return min(max(engines.values()), 100.0) if engines else None


def _check(status: int):
    if status & 0xFFFFFFFF:
        raise OSError(f"Windows counter error 0x{status & 0xFFFFFFFF:08X}")


def read_samples() -> list:
    """Returns (name, percent) for each program and engine."""
    pdh = ctypes.WinDLL("pdh")
    pointer, number = ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD)
    pdh.PdhOpenQueryW.argtypes = [wintypes.LPCWSTR, pointer, ctypes.POINTER(pointer)]
    pdh.PdhAddEnglishCounterW.argtypes = [pointer, wintypes.LPCWSTR, pointer, ctypes.POINTER(pointer)]
    pdh.PdhCollectQueryData.argtypes = [pointer]
    pdh.PdhGetFormattedCounterArrayW.argtypes = [pointer, wintypes.DWORD, number, number, pointer]
    pdh.PdhCloseQuery.argtypes = [pointer]

    query, counter = pointer(), pointer()
    _check(pdh.PdhOpenQueryW(None, None, ctypes.byref(query)))
    try:
        _check(pdh.PdhAddEnglishCounterW(query, COUNTER, None, ctypes.byref(counter)))
        _check(pdh.PdhCollectQueryData(query))
        time.sleep(SAMPLE_SECONDS)
        _check(pdh.PdhCollectQueryData(query))
        size, count = wintypes.DWORD(0), wintypes.DWORD(0)
        status = pdh.PdhGetFormattedCounterArrayW(counter, _DOUBLE, ctypes.byref(size), ctypes.byref(count), None)
        if status & 0xFFFFFFFF != _MORE_DATA:
            _check(status)
            return []
        buffer = ctypes.create_string_buffer(size.value)
        _check(pdh.PdhGetFormattedCounterArrayW(counter, _DOUBLE, ctypes.byref(size), ctypes.byref(count), buffer))
        items = ctypes.cast(buffer, ctypes.POINTER(_Item))
        return [(items[i].name, items[i].value.value) for i in range(count.value) if items[i].value.status in _VALID]
    finally:
        pdh.PdhCloseQuery(query)


def gpu_load() -> float | None:
    return busiest_engine(read_samples())
