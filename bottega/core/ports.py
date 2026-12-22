"""Who is listening on a local TCP port, and how much the processes of a command use.

Everything here only reads: no process is touched.
"""

import ctypes
import os
import socket
from ctypes import wintypes

_QUERY = 0x1000  # PROCESS_QUERY_LIMITED_INFORMATION
_LISTENERS = 3  # TCP_TABLE_OWNER_PID_LISTENER


def _function(library, name, result, *arguments):
    function = getattr(library, name)
    function.restype, function.argtypes = result, arguments
    return function


_kernel = ctypes.WinDLL("kernel32", use_last_error=True)
_iphlp = ctypes.WinDLL("iphlpapi", use_last_error=True)
_open = _function(_kernel, "OpenProcess", wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
_close = _function(_kernel, "CloseHandle", wintypes.BOOL, wintypes.HANDLE)
_image = _function(_kernel, "QueryFullProcessImageNameW", wintypes.BOOL, wintypes.HANDLE, wintypes.DWORD,
                   wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))
_times = _function(_kernel, "GetProcessTimes", wintypes.BOOL, wintypes.HANDLE,
                   *[ctypes.POINTER(wintypes.FILETIME)] * 4)
_table = _function(_iphlp, "GetExtendedTcpTable", wintypes.DWORD, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD),
                   wintypes.BOOL, wintypes.ULONG, ctypes.c_int, wintypes.ULONG)


class _Memory(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD), ("peak", ctypes.c_size_t),
                ("working_set", ctypes.c_size_t), ("quota", ctypes.c_size_t * 6)]


_memory = _function(_kernel, "K32GetProcessMemoryInfo", wintypes.BOOL, wintypes.HANDLE, ctypes.POINTER(_Memory),
                    wintypes.DWORD)


class _Row4(ctypes.Structure):
    _fields_ = [("state", wintypes.DWORD), ("address", wintypes.DWORD), ("port", wintypes.DWORD),
                ("remote_address", wintypes.DWORD), ("remote_port", wintypes.DWORD), ("pid", wintypes.DWORD)]


class _Row6(ctypes.Structure):
    _fields_ = [("address", ctypes.c_ubyte * 16), ("scope", wintypes.DWORD), ("port", wintypes.DWORD),
                ("remote_address", ctypes.c_ubyte * 16), ("remote_scope", wintypes.DWORD),
                ("remote_port", wintypes.DWORD), ("state", wintypes.DWORD), ("pid", wintypes.DWORD)]


def _listening(family: int, row) -> list:
    size = wintypes.DWORD(0)
    _table(None, ctypes.byref(size), False, family, _LISTENERS, 0)
    for _ in range(3):  # the table may grow between the two calls
        buffer = ctypes.create_string_buffer(size.value or 4)
        if _table(buffer, ctypes.byref(size), False, family, _LISTENERS, 0) == 0:
            count = wintypes.DWORD.from_buffer(buffer).value
            return (row * count).from_buffer(buffer, ctypes.sizeof(wintypes.DWORD))
    return []


def name_of(pid: int) -> str:
    """File name of the program of a process, or "" when Windows does not tell."""
    handle = _open(_QUERY, False, pid)
    if not handle:
        return ""
    try:
        buffer = ctypes.create_unicode_buffer(32768)
        length = wintypes.DWORD(len(buffer))
        return os.path.basename(buffer.value) if _image(handle, 0, buffer, ctypes.byref(length)) else ""
    finally:
        _close(handle)


def listener(port: int) -> tuple[int, str] | None:
    """``(pid, program)`` of who accepts connections to this port on this computer, or None."""
    for family, row in ((socket.AF_INET, _Row4), (socket.AF_INET6, _Row6)):
        for entry in _listening(int(family), row):
            if socket.ntohs(entry.port & 0xFFFF) == port:
                return entry.pid, name_of(entry.pid)
    return None


def usage(pid: int) -> tuple[int, int] | None:
    """``(processor time in 100 ns, memory in bytes)`` of a process, or None if it is gone."""
    handle = _open(_QUERY, False, pid)
    if not handle:
        return None
    try:
        times = [wintypes.FILETIME() for _ in range(4)]
        memory = _Memory(cb=ctypes.sizeof(_Memory))
        if not _times(handle, *map(ctypes.byref, times)) or not _memory(handle, ctypes.byref(memory), memory.cb):
            return None
        spent = sum(t.dwHighDateTime << 32 | t.dwLowDateTime for t in times[2:])
        return spent, memory.working_set
    finally:
        _close(handle)
