import json
import os

import pytest

from bottega.core.store import Store, empty_data


def data_named(name, headers=""):
    data = empty_data()
    data["projects"].append({
        "id": "p1", "name": name, "path": r"C:\x", "base": "http://127.0.0.1:8000", "open": True,
        "folders": [{"id": "f1", "kind": "commands", "name": "Ações", "open": True}],
        "commands": [{"id": "c1", "name": "Run", "cmd": 'echo "a & b" %PATH%', "shell": "CMD",
                      "sub": "", "port": None, "fav": False, "folder": "f1"}],
        "requests": [{"id": "r1", "name": "Users", "method": "GET", "url": "{{base}}/", "headers": headers,
                      "body": "", "folder": None}],
    })
    return data


def test_first_load_is_empty(tmp_path):
    assert Store(tmp_path).load() == (empty_data(), False)


def test_round_trip_creates_the_folder(tmp_path):
    store = Store(tmp_path / "data")
    store.save(data_named("one"))
    assert Store(tmp_path / "data").load() == (data_named("one"), False)
    assert not list((tmp_path / "data").glob("*.tmp"))


def test_previous_version_becomes_backup(tmp_path):
    store = Store(tmp_path)
    store.save(data_named("first"))
    store.save(data_named("second"))
    store.save(data_named("second"))  # saving the same content must not lose the older one
    assert json.loads((tmp_path / "data.json.bak").read_text(encoding="utf-8")) == data_named("first")


@pytest.mark.parametrize("garbage", [b'{"proj', b"\xff\xfe\x00", b"[]", b'{"version": 99}', b""])
def test_corrupt_file_is_kept_and_backup_restored(tmp_path, garbage):
    store = Store(tmp_path)
    store.save(data_named("first"))
    store.save(data_named("second"))
    (tmp_path / "data.json").write_bytes(garbage)
    data, recovered = store.load()
    assert recovered and data == data_named("first")
    [kept] = tmp_path.glob("data.json.corrupt-*")
    assert kept.read_bytes() == garbage
    assert Store(tmp_path).load() == (data_named("first"), False)


def test_corrupt_without_backup_gives_empty_data(tmp_path):
    (tmp_path / "data.json").write_text("nonsense")
    assert Store(tmp_path).load() == (empty_data(), True)
    assert list(tmp_path.glob("data.json.corrupt-*"))


def test_two_corrupt_files_are_both_kept(tmp_path):
    for text in ("one", "two"):
        (tmp_path / "data.json").write_text(text)
        Store(tmp_path).load()
    assert sorted(p.read_text() for p in tmp_path.glob("data.json.corrupt-*")) == ["one", "two"]


def test_missing_file_with_backup_is_recovered(tmp_path):
    store = Store(tmp_path)
    store.save(data_named("first"))
    store.save(data_named("second"))
    (tmp_path / "data.json").unlink()
    assert store.load() == (data_named("first"), True)


def test_save_never_overwrites_a_corrupt_file(tmp_path):
    store = Store(tmp_path)
    store.save(data_named("first"))
    (tmp_path / "data.json").write_text("half")
    store.save(data_named("second"))
    [kept] = tmp_path.glob("data.json.corrupt-*")
    assert kept.read_text() == "half"
    assert store.load() == (data_named("second"), False)


def test_failed_write_keeps_the_old_file(tmp_path, monkeypatch):
    store = Store(tmp_path)
    store.save(data_named("first"))

    def broken(*args):
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", broken)
    with pytest.raises(OSError):
        store.save(data_named("second"))
    monkeypatch.undo()
    assert store.load() == (data_named("first"), False)
    assert not list(tmp_path.glob("*.tmp"))


def test_save_rejects_invalid_data(tmp_path):
    store = Store(tmp_path)
    with pytest.raises(ValueError):
        store.save({"version": 1})
    assert not (tmp_path / "data.json").exists()


def test_export_and_import(tmp_path):
    source = Store(tmp_path / "a")
    source.save(data_named("shared"))
    source.export(tmp_path / "export.json")
    target = Store(tmp_path / "b")
    assert target.import_(tmp_path / "export.json") == data_named("shared")
    assert target.load() == (data_named("shared"), False)


def test_export_refuses_the_app_own_files(tmp_path):
    store = Store(tmp_path)
    store.save(data_named("one"))
    for name in ("data.json", "data.json.bak", "secrets.dat"):
        with pytest.raises(OSError):
            store.export(tmp_path / name)


def broken_command(**change):
    data = data_named("x")
    data["projects"][0]["commands"][0].update(change)
    return json.dumps(data)


@pytest.mark.parametrize("content", [
    "not json", "[]", "{}", '{"version": 1, "settings": {}, "projects": [{}]}',
    broken_command(cmd=5), broken_command(port="80"), broken_command(folder=3), "[" * 100000,
])
def test_invalid_import_changes_nothing(tmp_path, content):
    store = Store(tmp_path)
    store.save(data_named("before"))
    bad = tmp_path / "bad.json"
    bad.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        store.import_(bad)
    assert store.load() == (data_named("before"), False)
    assert not (tmp_path / "data.json.before-import").exists()


def test_import_of_a_missing_file_is_invalid(tmp_path):
    with pytest.raises(ValueError):
        Store(tmp_path).import_(tmp_path / "nope.json")


def test_import_keeps_a_copy_of_previous_data(tmp_path):
    store = Store(tmp_path)
    store.save(data_named("before"))
    good = tmp_path / "good.json"
    good.write_text(json.dumps(data_named("after")), encoding="utf-8-sig")
    store.import_(good)
    copy = (tmp_path / "data.json.before-import").read_text(encoding="utf-8")
    assert json.loads(copy) == data_named("before")
