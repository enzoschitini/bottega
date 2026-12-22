"""Sensitive header values, kept out of the data file in ``secrets.dat``.

The file is encrypted with DPAPI for the current Windows user: another user or another computer
cannot read it, and the values come back empty there.
"""

import copy
import ctypes
import json
import os
import re
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

import httpx

SENSITIVE = r"^(cookie|.*(auth|password|credential|session|token|secret|api-?key).*|.*[-_]key)$"
PLACEHOLDER = "{{secret}}"

# "  Name :  value  " -> everything before the value, name, value, trailing blanks
_HEADER = re.compile(r"^(\s*([^:\s][^:]*?)\s*:[ \t]*)(.*?)(\s*)$")
_UI_FORBIDDEN = 0x1
# Another program (an antivirus, the search indexer) may hold the file for an instant.
_REPLACE_PAUSES = (0.02, 0.05, 0.1, 0.2)
# The same rule as the sender: "localhost:8000/x" means http.
_BARE_LOCAL = re.compile(r"(localhost|127\.0\.0\.1)(:\d+)?([/?#]|$)", re.IGNORECASE)


def atomic_write(path: Path, content: bytes) -> None:
    """Write beside the target and swap, so that a crash leaves either the old or the new file."""
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        for pause in _REPLACE_PAUSES:
            try:
                os.replace(temporary, path)
                break
            except PermissionError:
                time.sleep(pause)
        else:
            os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def set_aside(path: Path) -> None:
    """Rename an unreadable file to ``<name>.corrupt-<timestamp>``, never replacing another."""
    stamp = time.strftime("%Y%m%d-%H%M%S")
    target, number = path.with_name(f"{path.name}.corrupt-{stamp}"), 1
    while target.exists():
        number += 1
        target = path.with_name(f"{path.name}.corrupt-{stamp}-{number}")
    path.rename(target)


class _Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_byte))]


def _dpapi(function: str, content: bytes) -> bytes:
    """``CryptProtectData`` or ``CryptUnprotectData`` for the current user. OSError on failure."""
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    call = getattr(crypt32, function)
    call.argtypes = [ctypes.POINTER(_Blob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                     ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_Blob)]
    call.restype = wintypes.BOOL
    buffer = ctypes.create_string_buffer(content, len(content))
    source = _Blob(len(content), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte)))
    result = _Blob()
    if not call(ctypes.byref(source), None, None, None, None, _UI_FORBIDDEN, ctypes.byref(result)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        kernel32.LocalFree(result.data)


def _origin(url: str) -> str:
    """Where a request goes: scheme, host and port, read with the library that sends it.

    An address without them is its own origin, so that any change to it is a different one.
    """
    text = url.strip()
    try:
        parsed = httpx.URL("http://" + text if _BARE_LOCAL.match(text) else text)
    except (httpx.InvalidURL, ValueError):
        return text
    if not parsed.scheme or not parsed.host:
        return text
    port = parsed.port or {"http": 80, "https": 443}.get(parsed.scheme)
    return f"{parsed.scheme}://{parsed.raw_host.decode()}:{port}"


def _sensitive_headers(data: dict, change) -> dict:
    """A copy of ``data`` where every sensitive value became ``change(key, value)``."""
    data = copy.deepcopy(data)
    for project in data["projects"]:
        for request in project["requests"]:
            seen: dict[str, int] = {}
            origin = _origin(request["url"].replace("{{base}}", project["base"]))
            lines = request["headers"].split("\n")
            for index, line in enumerate(lines):
                found = _HEADER.match(line)
                if not found or not re.match(SENSITIVE, found[2], re.IGNORECASE):
                    continue
                name = found[2].lower()
                seen[name] = seen.get(name, 0) + 1
                # A value is only given back to the same request going to the same origin.
                key = json.dumps([request["id"], origin, name, seen[name]])
                lines[index] = found[1] + change(key, found[3]) + found[4]
            request["headers"] = "\n".join(lines)
    return data


class SecretVault:
    def __init__(self, data_dir: Path):
        self.path = Path(data_dir) / "secrets.dat"

    def strip(self, data: dict) -> dict:
        """Store the sensitive values and put ``{{secret}}`` in their place."""
        values = self._read()
        before = dict(values)

        def keep(key, value):
            if not value or value == PLACEHOLDER:
                return value
            values[key] = value
            return PLACEHOLDER

        stripped = _sensitive_headers(data, keep)
        if values != before:
            self._write(values)
        return stripped

    def restore(self, data: dict) -> dict:
        """Put the stored values back; a missing one becomes an empty string."""
        values = self._read()
        return _sensitive_headers(data, lambda key, value: values.get(key, "") if value == PLACEHOLDER else value)

    def prune(self, stripped: dict) -> None:
        """Forget every value that no header of the (stripped) data refers to."""
        used = set()

        def note(key, value):
            if value == PLACEHOLDER:
                used.add(key)
            return value

        _sensitive_headers(stripped, note)
        values = self._read()
        if set(values) - used:
            self._write({key: value for key, value in values.items() if key in used})

    def _read(self) -> dict[str, str]:
        try:
            content = self.path.read_bytes()
        except FileNotFoundError:
            return {}
        try:
            return json.loads(_dpapi("CryptUnprotectData", content))
        except (OSError, ValueError):
            # Damaged, or written by another user or computer: kept, never overwritten.
            set_aside(self.path)
            return {}

    def _write(self, values: dict[str, str]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(self.path, _dpapi("CryptProtectData", json.dumps(values).encode()))
