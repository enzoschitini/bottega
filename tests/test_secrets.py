import json
import re

import pytest

from bottega.core.secrets import SENSITIVE, SecretVault
from bottega.core.store import Store, empty_data

from test_store import data_named

TOKEN = "Authorization: Bearer abc123"


def header_of(data):
    return data["projects"][0]["requests"][0]["headers"]


def every_file(folder):
    return b"".join(p.read_bytes() for p in folder.iterdir() if p.is_file())


def test_sensitive_names():
    for name in ["Authorization", "COOKIE", "Proxy-Authorization", "X-Auth-Token", "Client-Secret",
                 "X-API-Key", "apikey"]:
        assert re.match(SENSITIVE, name, re.IGNORECASE), name
    for name in ["Content-Type", "Accept", "Host"]:
        assert not re.match(SENSITIVE, name, re.IGNORECASE), name


def test_token_not_written_to_disk(tmp_path):
    store = Store(tmp_path)
    store.save(data_named("p", TOKEN))
    store.save(data_named("q", TOKEN))  # also covers the backup
    assert b"abc123" not in every_file(tmp_path)
    assert (tmp_path / "secrets.dat").exists()
    assert header_of(Store(tmp_path).load()[0]) == TOKEN


def test_strip_and_restore_keep_the_layout(tmp_path):
    headers = "Accept: text/plain\n  cookie :  a=1; b=2\nCookie: c=3\nX-Api-Key:k\nnot a header\n"
    vault = SecretVault(tmp_path)
    data = data_named("p", headers)
    stripped = vault.strip(data)
    assert header_of(data) == headers  # the argument is not changed
    assert header_of(stripped) == (
        "Accept: text/plain\n  cookie :  {{secret}}\nCookie: {{secret}}\nX-Api-Key:{{secret}}\nnot a header\n")
    assert header_of(SecretVault(tmp_path).restore(stripped)) == headers


def test_missing_value_becomes_empty(tmp_path):
    vault = SecretVault(tmp_path)
    assert header_of(vault.restore(data_named("p", "Authorization: {{secret}}"))) == "Authorization: "


def test_unreadable_vault_gives_empty_values_and_is_kept(tmp_path):
    Store(tmp_path).save(data_named("p", TOKEN))
    (tmp_path / "secrets.dat").write_bytes(b"from another computer")
    data, recovered = Store(tmp_path).load()
    assert header_of(data) == "Authorization: " and not recovered
    [kept] = tmp_path.glob("secrets.dat.corrupt-*")
    assert kept.read_bytes() == b"from another computer"


def test_export_has_no_secret(tmp_path):
    store = Store(tmp_path / "data")
    store.save(data_named("p", TOKEN))
    exported = tmp_path / "export.json"
    store.export(exported)
    assert "abc123" not in exported.read_text(encoding="utf-8")
    assert header_of(json.loads(exported.read_text(encoding="utf-8"))) == "Authorization: {{secret}}"
    # importing on the same computer brings the value back; elsewhere it is empty
    assert header_of(store.import_(exported)) == TOKEN
    assert header_of(Store(tmp_path / "other").import_(exported)) == "Authorization: "


def test_imported_plain_secret_is_encrypted(tmp_path):
    plain = tmp_path / "plain.json"
    plain.write_text(json.dumps(data_named("p", TOKEN)), encoding="utf-8")
    assert header_of(Store(tmp_path / "data").import_(plain)) == TOKEN
    assert b"abc123" not in every_file(tmp_path / "data")


def stored(folder):
    return SecretVault(folder)._read()


def test_deleted_request_removes_secret(tmp_path):
    store = Store(tmp_path)
    store.save(data_named("p", TOKEN))
    assert list(stored(tmp_path).values()) == ["Bearer abc123"]
    data = data_named("p")
    data["projects"][0]["requests"] = []
    store.save(data)
    assert stored(tmp_path) == {}


def test_removed_or_cleared_header_removes_secret(tmp_path):
    store = Store(tmp_path)
    for headers in ("", "Authorization: ", "Authorization: plain text removed\n"):
        store.save(data_named("p", TOKEN + "\nCookie: z"))
        store.save(data_named("p", headers))
        assert "z" not in stored(tmp_path).values()


def request_data(url, base="http://127.0.0.1:8000", headers=TOKEN):
    data = data_named("p", headers)
    data["projects"][0]["base"] = base
    data["projects"][0]["requests"][0]["url"] = url
    return data


def import_after_saving(tmp_path, saved, changed):
    store = Store(tmp_path / "data")
    store.save(saved)
    source = tmp_path / "in.json"
    changed["projects"][0]["requests"][0]["headers"] = "Authorization: {{secret}}"
    source.write_text(json.dumps(changed), encoding="utf-8")
    return header_of(store.import_(source))


@pytest.mark.parametrize("url, base", [
    ("http://evil.example/", "http://127.0.0.1:8000"),
    ("{{base}}/", "http://evil.example"),
    ("{{base}}/", "https://127.0.0.1:8000"),
    ("{{base}}/", "http://127.0.0.1:9000"),
    ("{{base}}.evil.example/", "http://good.example"),
    ("{{base}}@evil.example/", "http://127.0.0.1:8000"),
    ("evil.example/", "http://127.0.0.1:8000"),
])
def test_token_is_never_given_to_another_origin(tmp_path, url, base):
    saved = request_data("{{base}}/", "http://good.example" if "good" in base + url else "http://127.0.0.1:8000")
    assert import_after_saving(tmp_path, saved, request_data(url, base)) == "Authorization: "


@pytest.mark.parametrize("url, base", [
    ("{{base}}/other?page=2", "http://api.example"),
    ("HTTP://API.example:80/x", "http://unused.example"),
])
def test_token_follows_the_same_origin(tmp_path, url, base):
    saved = request_data("{{base}}/users", "http://api.example")
    assert import_after_saving(tmp_path, saved, request_data(url, base)) == TOKEN


def test_changing_the_address_in_the_app_keeps_the_token(tmp_path):
    store = Store(tmp_path)
    store.save(request_data("{{base}}/"))
    moved = request_data("{{base}}/", "http://other.example")
    store.save(moved)
    assert Store(tmp_path).load()[0] == moved
    assert len(stored(tmp_path)) == 1


def test_secrets_of_before_the_import_stay_recoverable(tmp_path):
    store = Store(tmp_path / "data")
    store.save(data_named("p", TOKEN))
    source = tmp_path / "empty.json"
    source.write_text(json.dumps(empty_data()), encoding="utf-8")
    store.import_(source)
    store.save(empty_data() | {"settings": {**empty_data()["settings"], "lang": "it"}})  # prunes
    assert stored(tmp_path / "data") == {}
    old = tmp_path / "old"
    old.mkdir()
    for name in ("data.json", "secrets.dat"):
        (old / name).write_bytes((tmp_path / "data" / f"{name}.before-import").read_bytes())
    assert header_of(Store(old).load()[0]) == TOKEN


@pytest.mark.parametrize("name", [
    "X-Auth", "Authentication", "X-Password", "Api-Credential", "X-Credentials", "X-Session-Id",
    "Ocp-Apim-Subscription-Key", "X-Functions-Key", "Private_Key", "x-goog-api-key",
])
def test_more_headers_are_secret(tmp_path, name):
    assert SecretVault(tmp_path).strip(data_named("p", f"{name}: v1"))["projects"][0]["requests"][0][
        "headers"] == f"{name}: {{{{secret}}}}"


@pytest.mark.parametrize("name", ["Accept", "Content-Type", "Keep-Alive", "Monkey", "X-Keyboard", "User-Agent"])
def test_ordinary_headers_stay_readable(tmp_path, name):
    assert SecretVault(tmp_path).strip(data_named("p", f"{name}: v1"))["projects"][0]["requests"][0][
        "headers"] == f"{name}: v1"
