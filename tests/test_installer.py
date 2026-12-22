"""The installer, against temporary folders. The registry is a fake: no test touches the real one."""

import ctypes
import importlib.util
import zipfile
from ctypes import wintypes
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parent.parent / "scripts" / "installer" / "installer.py"
spec = importlib.util.spec_from_file_location("installer", SOURCE)
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class FakeRegistry:
    def __init__(self):
        self.entry = None

    def add(self, values):
        self.entry = values

    def remove(self):
        self.entry = None


def payload(path, files):
    with zipfile.ZipFile(path, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    return path


@pytest.fixture
def box(tmp_path):
    (tmp_path / "menu").mkdir()
    zipped = payload(tmp_path / "payload.zip", {"Bottega/Bottega.exe": "v1", "Bottega/_internal/old.dll": "x",
                                                "Bottega/uninstall.exe": "u"})
    return tmp_path, tmp_path / "apps & (x)" / "Bottega", tmp_path / "menu", zipped, FakeRegistry()


def test_install_copies_the_app_and_registers_it(box):
    _, target, menu, zipped, registry = box
    installer.install(zipped, target, menu, registry)
    assert (target / "Bottega.exe").read_text() == "v1"
    assert (menu / "Bottega.lnk").is_file()
    assert registry.entry["DisplayName"] == "Bottega"
    assert registry.entry["UninstallString"] == f'"{target / "uninstall.exe"}"'


def test_update_replaces_the_program_and_keeps_the_data(box):
    tmp, target, menu, zipped, registry = box
    installer.install(zipped, target, menu, registry)
    (target / "data").mkdir()
    (target / "data" / "data.json").write_text("mine")
    newer = payload(tmp / "newer.zip", {"Bottega/Bottega.exe": "v2"})
    installer.install(newer, target, menu, registry)
    assert (target / "Bottega.exe").read_text() == "v2"
    assert not (target / "_internal").exists()  # nothing stale left behind
    assert (target / "data" / "data.json").read_text() == "mine"


def test_uninstall_removes_only_what_was_installed(box):
    _, target, menu, zipped, registry = box
    installer.install(zipped, target, menu, registry)
    (target / "data").mkdir()
    (target / "data" / "data.json").write_text("mine")
    (target / "notes.txt").write_text("also mine")
    installer.uninstall(target, menu, registry)
    assert sorted(p.relative_to(target).as_posix() for p in target.rglob("*")) == ["data", "data/data.json", "notes.txt"]
    assert not (menu / "Bottega.lnk").exists() and registry.entry is None


def test_uninstall_without_data_leaves_no_folder(box):
    _, target, menu, zipped, registry = box
    installer.install(zipped, target, menu, registry)
    installer.uninstall(target, menu, registry)
    assert not target.exists()


def test_a_tampered_list_cannot_delete_outside_the_folder(box):
    tmp, target, menu, zipped, registry = box
    installer.install(zipped, target, menu, registry)
    (tmp / "outside.txt").write_text("keep")
    (target / installer.MANIFEST).write_text(f'["../../outside.txt", {str(tmp / "outside.txt")!r}]'.replace("'", '"')
                                             .replace("\\\\", "/"))
    installer.uninstall(target, menu, registry)
    assert (tmp / "outside.txt").read_text() == "keep"


def test_payload_that_escapes_the_folder_is_refused(box):
    tmp, target, menu, _, registry = box
    bad = payload(tmp / "bad.zip", {"Bottega/../../evil.txt": "x"})
    with pytest.raises(installer.SetupError):
        installer.install(bad, target, menu, registry)
    assert not (tmp / "evil.txt").exists() and registry.entry is None


def test_nothing_changes_while_the_app_is_open(box):
    _, target, menu, zipped, registry = box
    installer.install(zipped, target, menu, registry)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.restype = wintypes.HANDLE
    handle = kernel32.CreateFileW(str(target / "Bottega.exe"), 0x80000000, 0, None, 3, 0, None)  # no sharing
    try:
        for action in (lambda: installer.install(zipped, target, menu, registry),
                       lambda: installer.uninstall(target, menu, registry)):
            with pytest.raises(installer.SetupError) as error:
                action()
            assert error.value.code == "running"
        assert (target / "_internal" / "old.dll").is_file() and registry.entry
    finally:
        kernel32.CloseHandle(wintypes.HANDLE(handle))


def test_messages_exist_in_the_three_languages():
    assert all(len(texts) == 3 and all(texts) for texts in installer.TEXT.values())
