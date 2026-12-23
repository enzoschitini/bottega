"""How busy the computer is, and keeping the screen on, through ``ctypes``.

Only readings, plus ``SetThreadExecutionState``, which lasts as long as the process and changes
no setting of Windows. The percentages are of the whole machine; ``None`` means unknown.
"""

import ctypes
import re
import threading
from collections.abc import Callable, Iterable
from ctypes import wintypes

ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002
ES_CONTINUOUS = 0x80000000

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


def _function(library, name, result, *arguments):
    function = getattr(library, name)
    function.restype, function.argtypes = result, arguments
    return function


# --- processor and memory -----------------------------------------------------------------

_filetime = ctypes.POINTER(ctypes.c_uint64)  # a FILETIME, read as one number
_get_system_times = _function(_kernel32, "GetSystemTimes", wintypes.BOOL,
                              _filetime, _filetime, _filetime)


class _MemoryStatus(ctypes.Structure):
    _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD)] + [
        (name, ctypes.c_uint64) for name in (
            "ullTotalPhys", "ullAvailPhys", "ullTotalPageFile", "ullAvailPageFile",
            "ullTotalVirtual", "ullAvailVirtual", "ullAvailExtendedVirtual")]


_global_memory_status = _function(_kernel32, "GlobalMemoryStatusEx", wintypes.BOOL,
                                  ctypes.POINTER(_MemoryStatus))


def system_times() -> tuple[int, int, int] | None:
    """(idle, kernel, user) time of all processors since start; kernel includes idle."""
    times = [ctypes.c_uint64() for _ in range(3)]
    if not _get_system_times(*map(ctypes.byref, times)):
        return None
    return tuple(t.value for t in times)


class Processor:
    """Processor use between one call of ``percent`` and the next."""

    def __init__(self, times: Callable[[], tuple[int, int, int] | None] = system_times):
        self._times = times
        self._before = None

    def percent(self) -> int | None:
        now, before = self._times(), self._before
        self._before = now
        if now is None or before is None:
            return None
        idle, kernel, user = (b - a for a, b in zip(before, now))
        total = kernel + user
        if total <= 0:
            return None
        return max(0, min(100, round((total - idle) * 100 / total)))


def memory_percent() -> int | None:
    status = _MemoryStatus(dwLength=ctypes.sizeof(_MemoryStatus))
    if not _global_memory_status(ctypes.byref(status)):
        return None
    return status.dwMemoryLoad


# --- graphics -----------------------------------------------------------------------------

_GPU_COUNTER = r"\GPU Engine(*)\Utilization Percentage"
# pid_<n>_luid_<a>_<b>_phys_<n>_eng_<n>_engtype_<type>
_ENGINE = re.compile(r"(luid_.+?_phys_\d+)_eng_\d+_engtype_(.*)$")
_PDH_FMT_DOUBLE = 0x00000200
_PDH_MORE_DATA = 0x800007D2
_VALID = (0, 1)  # PDH_CSTATUS_VALID_DATA, PDH_CSTATUS_NEW_DATA


class _CounterValue(ctypes.Structure):
    _fields_ = [("name", wintypes.LPWSTR), ("status", wintypes.DWORD), ("value", ctypes.c_double)]


def busiest_engine(values: Iterable[tuple[str, float]]) -> int | None:
    """As Task Manager shows it: what the processes use of each type of engine of each adapter,
    added up, and of those the largest."""
    totals: dict[tuple[str, str], float] = {}
    for name, value in values:
        if found := _ENGINE.search(name):
            totals[found.groups()] = totals.get(found.groups(), 0.0) + value
    if not totals:
        return None
    return max(0, min(100, round(max(totals.values()))))


class GpuCounter:
    """The PDH counter of the graphics engines. A sample is the use since the one before, and
    reading it can take a while: call it from a thread of its own, one call at a time."""

    def __init__(self):
        self._query = None
        self._counter = wintypes.HANDLE()

    def _open(self) -> None:
        pdh = ctypes.WinDLL("pdh")
        handle, dword, pointer = wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p
        status = wintypes.ULONG
        open_query = _function(pdh, "PdhOpenQueryW", status, wintypes.LPCWSTR, pointer,
                               ctypes.POINTER(handle))
        add = _function(pdh, "PdhAddEnglishCounterW", status, handle, wintypes.LPCWSTR, pointer,
                        ctypes.POINTER(handle))
        close = _function(pdh, "PdhCloseQuery", status, handle)
        self._collect = _function(pdh, "PdhCollectQueryData", status, handle)
        self._array = _function(pdh, "PdhGetFormattedCounterArrayW", status, handle, dword,
                                ctypes.POINTER(dword), ctypes.POINTER(dword), pointer)
        query = handle()
        if open_query(None, None, ctypes.byref(query)):
            raise OSError("no performance counters")
        if add(query, _GPU_COUNTER, None, ctypes.byref(self._counter)):
            close(query)
            raise OSError("no graphics counter")
        self._query = query
        self._collect(query)  # the first of the two readings a rate needs

    def sample(self) -> int | None:
        if self._query is None:
            self._open()
            return None
        if self._collect(self._query):
            return None
        size, count = wintypes.DWORD(), wintypes.DWORD()
        status = self._array(self._counter, _PDH_FMT_DOUBLE, ctypes.byref(size),
                             ctypes.byref(count), None)
        if status != _PDH_MORE_DATA:
            return None
        buffer = ctypes.create_string_buffer(size.value)
        if self._array(self._counter, _PDH_FMT_DOUBLE, ctypes.byref(size), ctypes.byref(count), buffer):
            return None
        items = (_CounterValue * count.value).from_buffer(buffer)
        # a process that has just started has no earlier reading: its value is not valid
        return busiest_engine((item.name, item.value) for item in items if item.status in _VALID)


class Background:
    """A slow reading taken in a daemon thread: ``latest`` returns the last one at once and asks
    for another."""

    def __init__(self, read: Callable[[], int | None]):
        self._read = read
        self._value = None
        self.busy = False

    def latest(self) -> int | None:
        if not self.busy:
            self.busy = True
            threading.Thread(target=self._run, daemon=True).start()
        return self._value

    def _run(self) -> None:
        try:
            self._value = self._read()
        except OSError:
            self._value = None
        finally:
            self.busy = False


# --- the screen ---------------------------------------------------------------------------

_set_execution_state = _function(_kernel32, "SetThreadExecutionState", wintypes.DWORD, wintypes.DWORD)


def set_execution_state(flags: int) -> int:
    """The previous state, or 0 if refused. It belongs to the calling thread."""
    return _set_execution_state(flags)
