"""``data.json``: written so that it survives crashes, with the secrets kept elsewhere."""

import copy
import json
import math
from pathlib import Path

from bottega.core.secrets import SecretVault, atomic_write, set_aside

VERSION = 1
MAX_DEPTH = 32  # a valid file needs 5
MAX_INTEGER = 2**53  # beyond it JavaScript does not keep the value

_SETTINGS = {
    "lang": ("en", "it", "pt"),
    "theme": ("dark", "light"),
    "shell": ("PowerShell", "CMD", "Git Bash"),
    "size": ("12", "13", "15", "17"),
    "onClose": ("tray", "quit"),
    "controls": ("mac", "windows"),
    "radius": ("0", "8", "12", "18", "24"),
    "cpu": ("on", "off"),
    "mem": ("on", "off"),
    "gpu": ("on", "off"),
    "awake": ("on", "off"),
    "agentMode": ("manual", "acceptEdits", "plan", "auto"),
    "agentModel": ("default", "opus", "sonnet", "haiku", "fable"),
    "agentEffort": ("default", "low", "medium", "high", "xhigh", "max"),
    "agentSound": ("none", "chime", "bell", "pop", "soft"),
    "agentVolume": tuple(str(n) for n in range(0, 101, 10)),
    "agentNotify": ("on", "off"),
    "agentMarkdown": ("on", "off"),
}

_PROJECT = {"id": str, "name": str, "path": str, "base": str}
_ITEMS = {
    "folders": {"id": str, "name": str},
    "commands": {"id": str, "name": str, "cmd": str, "shell": str},
    "requests": {"id": str, "name": str, "method": str, "url": str, "headers": str, "body": str},
}


def empty_data() -> dict:
    settings = {"lang": "en", "theme": "dark", "shell": "PowerShell", "size": "13", "onClose": "quit",
                "controls": "mac", "radius": "12", "cpu": "on", "mem": "on", "gpu": "on", "awake": "on",
                "agentMode": "manual", "agentModel": "default", "agentEffort": "default",
                "agentSound": "chime", "agentVolume": "60", "agentNotify": "on",
                "agentMarkdown": "off"}
    return {"version": VERSION, "settings": settings, "projects": []}


def _require(condition: bool) -> None:
    if not condition:
        raise ValueError("not a Bottega data file")


def _check(entry, fields: dict) -> None:
    _require(isinstance(entry, dict))
    _require(all(isinstance(entry.get(name), kind) for name, kind in fields.items()))


def _check_values(data) -> None:
    """Refuse what would break the interface or the next save, in any field. Not recursive."""
    pending = [(data, 0)]
    while pending:
        value, depth = pending.pop()
        _require(depth <= MAX_DEPTH)
        if isinstance(value, dict):
            pending += [(child, depth + 1) for pair in value.items() for child in pair]
        elif isinstance(value, list):
            pending += [(child, depth + 1) for child in value]
        elif isinstance(value, str):
            value.encode()  # a lone surrogate cannot be written: UnicodeEncodeError
        elif isinstance(value, float):
            _require(math.isfinite(value))
        elif isinstance(value, int):
            _require(abs(value) <= MAX_INTEGER)


def _validate(data) -> dict:
    """A normalized copy of ``data``, or ``ValueError``. Unknown fields are kept.

    Settings outside the allowed values take the default, and a reference to a folder that does
    not exist in the same project and section becomes ``None``.
    """
    _check_values(data)
    _require(isinstance(data, dict) and data.get("version") == VERSION)
    _require(isinstance(data.get("settings"), dict) and isinstance(data.get("projects"), list))
    data = copy.deepcopy(data)

    defaults = empty_data()["settings"]
    # Data from before these settings kept "tray" without it having been chosen: the close button
    # now quits, and going to the tray is picked again on the settings screen.
    if "controls" not in data["settings"]:
        data["settings"]["onClose"] = defaults["onClose"]
    for name, allowed in _SETTINGS.items():
        if data["settings"].get(name) not in allowed:
            data["settings"][name] = defaults[name]

    ids: set[str] = set()

    def unique(entry):
        _require(entry["id"] not in ids)
        ids.add(entry["id"])

    for project in data["projects"]:
        _check(project, _PROJECT)
        unique(project)
        for section, fields in _ITEMS.items():
            _require(isinstance(project.get(section), list))
            for item in project[section]:
                _check(item, fields)
                unique(item)
        errors = project.get("errors", [])
        _require(isinstance(errors, list) and all(isinstance(entry, dict) for entry in errors))
        folders = {folder["id"] for folder in project["folders"]}
        for folder in project["folders"]:
            _require(isinstance(folder.get("pos"), int | float | None))
        for section in ("commands", "requests"):
            for item in project[section]:
                _require(isinstance(item.get("pos"), int | float | None))
                _require(isinstance(item.get("boot"), bool | None))
                _require(isinstance(item.get("terminal"), bool | None))
                _require(isinstance(item.get("desc"), str | None))
                _require(isinstance(item.get("folder"), str | None))
                _require(isinstance(item.get("sub"), str | None))
                _require(isinstance(item.get("port"), int | float | None))
                if item.get("folder") not in folders:
                    item["folder"] = None
    return data


def _not_a_number(text: str):
    raise ValueError(f"{text} is not JSON")


def _parse(content: bytes) -> dict:
    """The data in ``content``; ``ValueError`` if it is damaged or something else."""
    try:
        return _validate(json.loads(content.decode("utf-8-sig"), parse_constant=_not_a_number))
    except RecursionError as error:
        raise ValueError("not a Bottega data file") from error


def _encode(data: dict) -> bytes:
    return json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False).encode()


class Store:
    def __init__(self, data_dir: Path, secrets: SecretVault | None = None):
        self.data_dir = Path(data_dir)
        self.secrets = secrets or SecretVault(self.data_dir)
        self.path = self.data_dir / "data.json"
        self.backup = self.data_dir / "data.json.bak"
        self.lost = False  # the last load found damaged data and nothing to restore it from

    def load(self) -> tuple[dict, bool]:
        """``(data, recovered)``; ``recovered`` means that the backup took the file's place.

        Damaged files, the backup included, are renamed and never lost.
        """
        existed = self.path.exists() or self.backup.exists()
        self.lost = False
        data, recovered = self._read(self.path), False
        if data is None:
            data = self._read(self.backup)
            if data is None:
                self.lost = existed
                return empty_data(), False
            atomic_write(self.path, self.backup.read_bytes())
            recovered = True
        return self.secrets.restore(data), recovered

    def save(self, data: dict) -> None:
        """``ValueError`` if ``data`` is not valid, ``OSError`` if it cannot be written."""
        self.secrets.prune(self._write(_validate(data)))

    def export(self, path: Path) -> None:
        """A copy without the secret values, wherever the user wants it."""
        path = Path(path)
        own = path.parent.resolve() == self.data_dir.resolve()
        if own and path.name.lower().startswith(("data.json", "secrets.dat")):
            raise OSError("this file belongs to the application")
        data = self.secrets.strip(self.load()[0])
        # What happened on this computer stays here: it may quote output of the user's programs.
        data.pop("metrics", None)
        for project in data["projects"]:
            project.pop("errors", None)
        atomic_write(path, _encode(data))

    def import_(self, path: Path) -> dict:
        """Replace the data with the file's; ``ValueError`` (and no change) if it is invalid."""
        try:
            data = _parse(Path(path).read_bytes())
        except OSError as error:
            raise ValueError("cannot read the file") from error
        self._keep_before_import()
        self._write(data)
        return self.load()[0]

    def _keep_before_import(self) -> None:
        """Copies of the data and of its secrets, which the next save would prune."""
        if self._read(self.path) is not None:
            atomic_write(self.data_dir / "data.json.before-import", self.path.read_bytes())
        copy_of_secrets = self.data_dir / "secrets.dat.before-import"
        if self.secrets.path.exists():
            atomic_write(copy_of_secrets, self.secrets.path.read_bytes())
        else:
            copy_of_secrets.unlink(missing_ok=True)

    def _read(self, path: Path) -> dict | None:
        """The data in ``path``; ``None`` if there is none. A damaged file is renamed."""
        try:
            return _parse(path.read_bytes())
        except FileNotFoundError:
            return None
        except ValueError:
            set_aside(path)
            return None

    def _write(self, data: dict) -> dict:
        """Write ``data`` without its secrets and return what was written."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        stripped = self.secrets.strip(data)
        content = _encode(stripped)
        if self._read(self.path) is not None:
            previous = self.path.read_bytes()
            if previous == content:
                return stripped
            atomic_write(self.backup, previous)
        atomic_write(self.path, content)
        return stripped
