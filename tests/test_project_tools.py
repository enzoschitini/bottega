"""Core of the project tools: ports, command detection, the repository file and usage figures."""

import json
import os
import socket

import pytest

from bottega.core import ports, project
from bottega.core.store import Store, empty_data
from bottega.core.terminal import TerminalManager

from helpers import free_port, wait_until


def test_listener_finds_the_process_on_a_local_port():
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        pid, name = ports.listener(server.getsockname()[1])
    assert pid == os.getpid()
    assert name.lower().startswith("python")


def test_listener_of_a_free_port_is_none():
    assert ports.listener(free_port()) is None


def test_detect_reads_the_project_files_and_runs_nothing(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname='x'\ndependencies=[]\n[dependency-groups]\ndev=['pytest','ruff']\n", encoding="utf-8")
    (tmp_path / "package.json").write_text(
        json.dumps({"scripts": {"build": "vite build", "x & calc": "boom", "dev": "vite"}}), encoding="utf-8")
    (tmp_path / "compose.yaml").write_text("services: {}", encoding="utf-8")
    found = {item["cmd"]: item["file"] for item in project.detect(str(tmp_path))}
    assert found == {
        "uv sync": "pyproject.toml", "uv run pytest": "pyproject.toml",
        "uv run ruff check .": "pyproject.toml", "uv run ruff format .": "pyproject.toml",
        "npm run build": "package.json", "npm run dev": "package.json",
        "docker compose up": "compose.yaml",
    }
    assert sorted(p.name for p in tmp_path.iterdir()) == ["compose.yaml", "package.json", "pyproject.toml"]


@pytest.mark.parametrize("content", ["not toml [", "", "[" * 100000])
def test_detect_ignores_damaged_files(tmp_path, content):
    (tmp_path / "pyproject.toml").write_text(content, encoding="utf-8")
    (tmp_path / "package.json").write_text(content, encoding="utf-8")
    assert [item for item in project.detect(str(tmp_path)) if item["file"] == "package.json"] == []


def test_detect_of_a_missing_folder_is_empty(tmp_path):
    assert project.detect(str(tmp_path / "gone")) == []
    assert project.detect("") == []


def test_repository_file_round_trip(tmp_path):
    text = json.dumps({"name": "x", "commands": [{"name": "A", "command": "dir", "shell": "CMD", "port": 80}],
                       "requests": [{"name": "R", "method": "get", "url": "{{base}}/", "headers": ["A: 1"]}]})
    assert project.write_repo(str(tmp_path), text) == ""
    assert project.read_repo(str(tmp_path)) == {
        "commands": [{"name": "A", "cmd": "dir", "shell": "CMD", "sub": "", "port": 80, "boot": False}],
        "requests": [{"name": "R", "method": "GET", "url": "{{base}}/", "headers": "A: 1", "body": ""}],
    }


def test_repository_file_refuses_what_could_mislead(tmp_path):
    commands = [
        {"name": "two lines", "command": "dir\ncalc"},
        {"name": "hidden", "command": "dir \u202e calc"},
        {"name": "escapes", "command": "dir", "sub": "..\\..\\Windows"},
        {"name": "absolute", "command": "dir", "sub": "C:\\Windows"},
        {"name": "ok", "command": "dir", "shell": "bash", "port": "80"},
    ]
    (tmp_path / "bottega.json").write_text(json.dumps({"commands": commands}), encoding="utf-8")
    assert project.read_repo(str(tmp_path))["commands"] == [
        {"name": "ok", "cmd": "dir", "shell": "PowerShell", "sub": "", "port": None, "boot": False}]


@pytest.mark.parametrize("content", [b"nope", b"[]", b'{"commands": 3}', b"\xff\xfe", b"x" * (1 << 21)])
def test_repository_file_that_is_not_one(tmp_path, content):
    (tmp_path / "bottega.json").write_bytes(content)
    assert project.read_repo(str(tmp_path)) is None


def test_repository_file_needs_the_folder(tmp_path):
    assert project.read_repo(str(tmp_path)) is None
    assert project.write_repo(str(tmp_path / "gone"), "{}") == "cwd_missing"
    assert not (tmp_path / "gone").exists()


def test_stats_and_owner_of_a_running_command(tmp_path):
    manager = TerminalManager(lambda *a: None, lambda *a: None)
    try:
        manager.start("s1", "CMD", str(tmp_path), "ping -n 20 127.0.0.1 >nul")
        assert wait_until(lambda: manager.stats().get("s1", {}).get("mem", 0) > 0)
        assert manager.stats()["s1"]["cpu"] >= 0
        pid = manager.pids("s1")[0]
        assert manager.owner_of(pid) == "s1"
        assert manager.owner_of(os.getpid()) is None
    finally:
        manager.kill_all()
    assert manager.stats() == {}


def test_folders_hold_commands_and_requests_together(tmp_path):
    data = empty_data()
    data["projects"].append({
        "id": "p", "name": "x", "path": "", "base": "", "open": True,
        "folders": [{"id": "f", "name": "Both", "open": True, "pos": 1}],
        "commands": [{"id": "c", "name": "", "cmd": "", "shell": "CMD", "folder": "f", "pos": 1, "boot": True}],
        "requests": [{"id": "r", "name": "", "method": "GET", "url": "", "headers": "", "body": "", "folder": "f"}],
        "errors": [{"name": "c", "line": "boom", "count": 1, "report": "secret text", "hidden": 0, "when": "10:00"}],
    })
    data["metrics"] = {"2026-12-22": {"runs": 1, "fails": {}}}
    store = Store(tmp_path / "data")
    store.save(data)
    loaded = store.load()[0]
    assert loaded == data
    store.export(tmp_path / "out.json")
    exported = json.loads((tmp_path / "out.json").read_text(encoding="utf-8"))
    assert "errors" not in exported["projects"][0] and "metrics" not in exported


@pytest.mark.parametrize("field, value", [("errors", 3), ("errors", [3]), ("pos", "a"), ("boot", "yes")])
def test_new_fields_of_the_wrong_type_are_refused(tmp_path, field, value):
    command = {"id": "c", "name": "", "cmd": "", "shell": "CMD"}
    entry = {"id": "p", "name": "x", "path": "", "base": "", "open": True,
             "folders": [], "commands": [command], "requests": []}
    (entry if field == "errors" else command)[field] = value
    with pytest.raises(ValueError):
        Store(tmp_path).save({**empty_data(), "projects": [entry]})


def test_repository_file_keeps_terminals_and_descriptions(tmp_path):
    commands = [{"name": "A", "command": "dir", "description": " lists "},
                {"name": "T", "terminal": True, "shell": "CMD", "sub": "web", "description": "free shell",
                 "command": "calc", "port": 80, "startWithProject": True},
                {"name": "hidden", "command": "dir", "description": "a \u202e b"}]
    requests = [{"name": "R", "method": "GET", "url": "{{base}}/", "description": "health"}]
    (tmp_path / "bottega.json").write_text(json.dumps({"commands": commands, "requests": requests}), encoding="utf-8")

    result = project.read_repo(str(tmp_path))

    assert result["commands"] == [
        {"name": "A", "cmd": "dir", "shell": "PowerShell", "sub": "", "port": None, "boot": False, "desc": "lists"},
        {"name": "T", "cmd": "", "shell": "CMD", "sub": "web", "port": None, "boot": False, "desc": "free shell",
         "terminal": True},
        {"name": "hidden", "cmd": "dir", "shell": "PowerShell", "sub": "", "port": None, "boot": False},
    ]
    assert result["requests"][0]["desc"] == "health"
