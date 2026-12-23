"""What is read from, and written to, a project folder of the user.

``detect`` and ``read_repo`` only read. ``write_repo`` writes one file, ``bottega.json``, when the
user asks for it. Nothing here runs anything.
"""

import json
import os
import re
import tomllib
import unicodedata
from pathlib import Path

from bottega.core.secrets import atomic_write
from bottega.core.terminal import SHELLS

REPO_FILE = "bottega.json"
_MAX_BYTES = 1 << 20
_MAX_ITEMS = 200
_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS")
# A script name becomes part of a command line: only names no shell reads as anything else.
_SCRIPT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]*")


def _folder(path: str) -> Path | None:
    return Path(path) if path and os.path.isdir(path) else None


def _read(path: Path) -> str | None:
    try:
        with path.open("rb") as file:
            content = file.read(_MAX_BYTES + 1)
        return content.decode("utf-8-sig") if len(content) <= _MAX_BYTES else None
    except (OSError, UnicodeDecodeError):
        return None


def _parsed(path: Path, parse):
    text = _read(path)
    if text is None:
        return None
    try:
        return parse(text)
    except (ValueError, RecursionError):
        return None


def _mentions(value, word: str) -> bool:
    """True if a dependency list or a tool table of ``pyproject.toml`` names ``word``."""
    if isinstance(value, dict):
        return word in value or any(_mentions(child, word) for child in value.values())
    if isinstance(value, list):
        return any(_mentions(child, word) for child in value)
    return isinstance(value, str) and re.match(rf"{word}(?![\w-])", value) is not None


def detect(path: str) -> list[dict]:
    """``[{name, cmd, file}]`` of the commands the files of the folder suggest."""
    folder = _folder(path)
    if folder is None:
        return []
    found = []

    def add(name, cmd, file):
        found.append({"name": name, "cmd": cmd, "file": file})

    python = _parsed(folder / "pyproject.toml", tomllib.loads)
    if python:
        add("Install dependencies", "uv sync", "pyproject.toml")
        if _mentions(python, "pytest"):
            add("Run the tests", "uv run pytest", "pyproject.toml")
        if _mentions(python, "ruff"):
            add("Lint", "uv run ruff check .", "pyproject.toml")
            add("Format", "uv run ruff format .", "pyproject.toml")
    package = _parsed(folder / "package.json", json.loads)
    scripts = package.get("scripts") if isinstance(package, dict) else None
    if isinstance(scripts, dict):
        for name in scripts:
            if _SCRIPT.fullmatch(name):
                add(f"Web: {name}", f"npm run {name}", "package.json")
    for file in ("compose.yaml", "compose.yml", "docker-compose.yaml", "docker-compose.yml"):
        if (folder / file).is_file():
            add("Services up", "docker compose up", file)
            break
    return found[:_MAX_ITEMS]


def _visible(text: str) -> bool:
    """One line with nothing that hides or reorders characters on screen."""
    return not any(unicodedata.category(char) in ("Cc", "Cf", "Cs", "Zl", "Zp") for char in text)


def _string(entry: dict, key: str) -> str:
    value = entry.get(key, "")
    return value.strip() if isinstance(value, str) and _visible(value.strip()) else ""


def _described(item: dict, entry: dict) -> dict:
    """``item`` with the entry's description, if it has one that can be shown."""
    if text := _string(entry, "description"):
        item["desc"] = text
    return item


def _command(entry) -> dict | None:
    if not isinstance(entry, dict):
        return None
    terminal = entry.get("terminal") is True  # a free shell: whatever it says to run is ignored
    name, cmd = _string(entry, "name"), "" if terminal else _string(entry, "command")
    sub = entry.get("sub", "")
    if not name or not (cmd or terminal) or not isinstance(sub, str) or not _visible(sub):
        return None
    sub = sub.replace("/", "\\").strip("\\")
    if ":" in sub or ".." in sub.split("\\"):  # the command must stay inside the project
        return None
    port, shell = entry.get("port"), entry.get("shell")
    item = {"name": name, "cmd": cmd, "shell": shell if shell in SHELLS else "PowerShell", "sub": sub,
            "port": port if not terminal and type(port) is int and 0 < port < 65536 else None,
            "boot": not terminal and entry.get("startWithProject") is True}
    if terminal:
        item["terminal"] = True
    return _described(item, entry)


def _request(entry) -> dict | None:
    if not isinstance(entry, dict):
        return None
    name, url, method = _string(entry, "name"), _string(entry, "url"), _string(entry, "method").upper()
    headers = entry.get("headers", [])
    if not name or not url or method not in _METHODS or not isinstance(headers, list):
        return None
    if not all(isinstance(line, str) and _visible(line) for line in headers):
        return None
    return _described({"name": name, "method": method, "url": url, "headers": "\n".join(headers), "body": ""}, entry)


def read_repo(path: str) -> dict | None:
    """``{commands, requests}`` of the folder's ``bottega.json``; None if there is no valid one."""
    folder = _folder(path)
    data = _parsed(folder / REPO_FILE, json.loads) if folder else None
    if not isinstance(data, dict):
        return None
    result = {}
    for section, build in (("commands", _command), ("requests", _request)):
        entries = data.get(section, [])
        if not isinstance(entries, list):
            return None
        result[section] = [item for item in map(build, entries[:_MAX_ITEMS]) if item]
    return result


def write_repo(path: str, text: str) -> str:
    """``""``, ``"cwd_missing"`` or ``"save_failed"``."""
    folder = _folder(path)
    if folder is None:
        return "cwd_missing"
    try:
        atomic_write(folder / REPO_FILE, (text.rstrip("\n") + "\n").encode())
    except (OSError, UnicodeError):
        return "save_failed"
    return ""
