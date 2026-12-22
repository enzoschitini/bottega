import json
import re

from bottega.core.secrets import SENSITIVE, SecretVault
from bottega.core.store import Store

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
    assert stored(tmp_path) == {"r1:authorization": "Bearer abc123"}
    data = data_named("p")
    data["projects"][0]["requests"] = []
    store.save(data)
    assert stored(tmp_path) == {}


def test_removed_or_cleared_header_removes_secret(tmp_path):
    store = Store(tmp_path)
    for headers in ("", "Authorization: ", "Authorization: plain text removed\n"):
        store.save(data_named("p", TOKEN + "\nCookie: z"))
        store.save(data_named("p", headers))
        assert "r1:cookie" not in stored(tmp_path)
