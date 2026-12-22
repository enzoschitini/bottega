"""``data.json``: written so that it survives crashes, with the secrets kept elsewhere."""

import json
from pathlib import Path

from bottega.core.secrets import SecretVault, atomic_write, set_aside

VERSION = 1

_PROJECT = {"id": str, "name": str, "path": str, "base": str}
_ITEMS = {
    "folders": {"id": str, "kind": str, "name": str},
    "commands": {"id": str, "name": str, "cmd": str, "shell": str},
    "requests": {"id": str, "name": str, "method": str, "url": str, "headers": str, "body": str},
}


def empty_data() -> dict:
    settings = {"lang": "en", "theme": "dark", "shell": "PowerShell", "size": "13", "onClose": "tray"}
    return {"version": VERSION, "settings": settings, "projects": []}


def _require(condition: bool) -> None:
    if not condition:
        raise ValueError("not a Bottega data file")


def _check(entry, fields: dict) -> None:
    _require(isinstance(entry, dict))
    _require(all(isinstance(entry.get(name), kind) for name, kind in fields.items()))


def _validate(data) -> dict:
    """``data`` if the interface can work with it, else ``ValueError``. Extra fields are kept."""
    _require(isinstance(data, dict) and data.get("version") == VERSION)
    _require(isinstance(data.get("settings"), dict) and isinstance(data.get("projects"), list))
    _require(all(isinstance(value, str) for value in data["settings"].values()))
    for project in data["projects"]:
        _check(project, _PROJECT)
        for section, fields in _ITEMS.items():
            _require(isinstance(project.get(section), list))
            for item in project[section]:
                _check(item, fields)
                _require(isinstance(item.get("folder"), str | None))
                _require(isinstance(item.get("sub"), str | None))
                _require(isinstance(item.get("port"), int | float | None))
    return data


def _parse(content: bytes) -> dict:
    """The data in ``content``; ``ValueError`` if it is damaged or something else."""
    try:
        return _validate(json.loads(content.decode("utf-8-sig")))
    except RecursionError as error:
        raise ValueError("not a Bottega data file") from error


def _encode(data: dict) -> bytes:
    return json.dumps(data, ensure_ascii=False, indent=2).encode()


class Store:
    def __init__(self, data_dir: Path, secrets: SecretVault | None = None):
        self.data_dir = Path(data_dir)
        self.secrets = secrets or SecretVault(self.data_dir)
        self.path = self.data_dir / "data.json"
        self.backup = self.data_dir / "data.json.bak"

    def load(self) -> tuple[dict, bool]:
        """``(data, recovered)``. A damaged file is renamed and the backup takes its place."""
        data, recovered = self._current()
        if data is None:
            try:
                content = self.backup.read_bytes()
                data = _parse(content)
            except (FileNotFoundError, ValueError):
                return empty_data(), recovered
            atomic_write(self.path, content)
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
        atomic_write(path, _encode(self.secrets.strip(self.load()[0])))

    def import_(self, path: Path) -> dict:
        """Replace the data with the file's; ``ValueError`` (and no change) if it is invalid."""
        try:
            data = _parse(Path(path).read_bytes())
        except OSError as error:
            raise ValueError("cannot read the file") from error
        current, _ = self._current()
        if current is not None:
            atomic_write(self.data_dir / "data.json.before-import", self.path.read_bytes())
        # No pruning here: the copy above keeps its secrets until the next save.
        self._write(data)
        return self.load()[0]

    def _current(self) -> tuple[dict | None, bool]:
        """``(data.json as stored, was damaged)``. A damaged file is renamed, never lost."""
        try:
            return _parse(self.path.read_bytes()), False
        except FileNotFoundError:
            return None, False
        except ValueError:
            set_aside(self.path)
            return None, True

    def _write(self, data: dict) -> dict:
        """Write ``data`` without its secrets and return what was written."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        stripped = self.secrets.strip(data)
        content = _encode(stripped)
        if self._current()[0] is not None:
            previous = self.path.read_bytes()
            if previous == content:
                return stripped
            atomic_write(self.backup, previous)
        atomic_write(self.path, content)
        return stripped
