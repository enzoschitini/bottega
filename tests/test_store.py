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
    assert Store(tmp_path).load() == (empty_data(), False)  # nothing was restored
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


@pytest.mark.parametrize("damaged", [True, False])
def test_invalid_backup_is_set_aside_and_nothing_is_claimed(tmp_path, damaged):
    if damaged:
        (tmp_path / "data.json").write_text("nonsense")
    (tmp_path / "data.json.bak").write_text("also nonsense")
    assert Store(tmp_path).load() == (empty_data(), False)
    [kept] = tmp_path.glob("data.json.bak.corrupt-*")
    assert kept.read_text() == "also nonsense"
    assert not (tmp_path / "data.json.bak").exists()


def with_extra(text):
    """A valid file plus one unknown field holding ``text`` as raw JSON."""
    return json.dumps(data_named("x"))[:-1] + ', "extra": ' + text + "}"


@pytest.mark.parametrize("content", [
    broken_command(port=float("nan")), broken_command(port=float("inf")),
    broken_command(port=None).replace('"port": null', '"port": 1e999'), broken_command(port=10 ** 30),
    with_extra("-Infinity"), with_extra("NaN"), with_extra("[" * 100 + "]" * 100),
    with_extra("[" * 100000 + "]" * 100000), with_extra('{"a":' * 900 + "1" + "}" * 900),
    with_extra(r'"\ud800"'),
])
def test_values_the_interface_cannot_read_are_refused(tmp_path, content):
    store = Store(tmp_path)
    store.save(data_named("before"))
    bad = tmp_path / "bad.json"
    bad.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        store.import_(bad)
    assert store.load() == (data_named("before"), False)
    assert not (tmp_path / "data.json.before-import").exists()


def test_save_refuses_nan(tmp_path):
    data = data_named("x")
    data["projects"][0]["commands"][0]["port"] = float("nan")
    with pytest.raises(ValueError):
        Store(tmp_path).save(data)


@pytest.mark.parametrize("section, index", [
    ("folders", "c1"), ("commands", "r1"), ("requests", "p1"), ("commands", "f1"),
])
def test_duplicate_ids_are_refused(tmp_path, section, index):
    data = data_named("x")
    data["projects"][0][section][0]["id"] = index
    with pytest.raises(ValueError):
        Store(tmp_path).save(data)


def test_duplicate_project_and_item_across_projects_are_refused(tmp_path):
    data = data_named("x")
    data["projects"].append(data_named("y")["projects"][0])
    with pytest.raises(ValueError):
        Store(tmp_path).save(data)


@pytest.mark.parametrize("folder", ["gone", "f2"])
def test_reference_to_a_missing_or_wrong_folder_becomes_null(tmp_path, folder):
    data = data_named("x")
    project = data["projects"][0]
    project["folders"].append({"id": "f2", "kind": "requests", "name": "", "open": True})
    project["commands"][0]["folder"] = folder
    project["requests"][0]["folder"] = "f1"  # a folder of commands
    source = tmp_path / "in.json"
    source.write_text(json.dumps(data), encoding="utf-8")
    loaded = Store(tmp_path / "data").import_(source)["projects"][0]
    assert loaded["commands"][0]["folder"] is None and loaded["requests"][0]["folder"] is None


def test_save_does_not_change_the_argument(tmp_path):
    data = data_named("x")
    data["projects"][0]["commands"][0]["folder"] = "gone"
    Store(tmp_path).save(data)
    assert data["projects"][0]["commands"][0]["folder"] == "gone"


def test_settings_outside_the_allowed_values_fall_back(tmp_path):
    data = data_named("x")
    data["settings"] = {"lang": "xx", "theme": "light", "shell": "bash", "size": 99, "onClose": ["quit"]}
    source = tmp_path / "in.json"
    source.write_text(json.dumps(data), encoding="utf-8")
    assert Store(tmp_path / "data").import_(source)["settings"] == {**empty_data()["settings"], "theme": "light"}


def test_load_says_when_damaged_data_could_not_be_restored(tmp_path):
    store = Store(tmp_path)
    assert store.load() and store.lost is False  # first run
    store.path.write_text("{ half", encoding="utf-8")
    assert store.load() == (empty_data(), False) and store.lost is True
    assert store.load() and store.lost is False  # said once: the damaged file was set aside
