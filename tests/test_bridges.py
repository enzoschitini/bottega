import shutil

from helpers import run_js, wait_until

from bottega import app as bottega_app
from bottega import web


def test_bridges_registered(js):
    assert js("Object.keys(api).sort()") == ["agent", "http", "project", "store", "system", "terminal", "windowApi"]


def test_store_load_returns_empty_data(js):
    assert js("api.store.load().then(r => r.data.projects)") == []


def test_compound_values_travel_as_objects(js):
    assert isinstance(js("api.terminal.shells()"), list)
    assert js("api.http.fromCurl('not a curl')") is None


def test_every_slot_and_signal_of_the_contract_exists(js):
    contract = {
        "terminal": ["start", "write", "resize", "kill", "shells", "output", "exited"],
        "store": ["load", "save", "exportData", "importData", "pickFolder"],
        "http": ["send", "waitPort", "cancel", "toCurl", "fromCurl", "response", "portReady"],
        "system": ["stats", "keepAwake"],
        "agent": ["load", "save", "start", "send", "files", "configure", "answer", "interrupt", "close", "event"],
        "windowApi": ["minimize", "close", "toggleMaximize", "startDrag", "startResize",
                      "applySettings", "quit", "flushed", "notify"],
    }
    for name, members in contract.items():
        for member in members:
            assert js(f"typeof bridgeObjects.{name}.{member}") != "undefined", f"{name}.{member}"
            assert js(f"typeof createMockBridge().{name}.{member}") != "undefined", f"mock {name}.{member}"
            assert js(f"typeof api.{name}.{member}") != "undefined", f"api {name}.{member}"


def test_mock_behaves_like_the_bridge(js):
    assert js("""new Promise(done => createMockBridge().store.load(t => done(JSON.parse(t))))""") == js(
        "api.store.load()"
    )


def test_http_signal_is_delivered_as_an_object(js):
    result = js("""new Promise(done => {
        api.http.response.connect((rid, value) => done([rid, typeof value]));
        api.http.send('r1', {method: 'GET', url: 'x', headers: '', body: '', base: ''});
    })""")
    assert result == ["r1", "object"]


def test_inside_the_app_a_broken_channel_is_shown_and_the_mock_is_not_used(qtbot, data_dir, tmp_path, monkeypatch):
    """With the mock in its place the app would look right and lose everything typed into it."""
    broken = tmp_path / "ui"
    shutil.copytree(web.UI_DIR, broken)
    index = broken / "index.html"
    html = index.read_text(encoding="utf-8")
    tag = '<script src="vendor/qtwebchannel/qwebchannel.js"></script>'
    assert tag in html
    index.write_text(html.replace(tag, ""), encoding="utf-8")
    monkeypatch.setattr(web, "UI_DIR", broken.resolve())
    view = bottega_app.create_view(str(data_dir))
    loaded = []
    view.loadFinished.connect(loaded.append)
    view.show()
    try:
        assert wait_until(lambda: loaded, 20)
        shown = "document.getElementById('bridgeError')?.textContent ?? ''"
        assert wait_until(lambda: "could not connect" in run_js(view, shown), 20)
        assert run_js(view, "[bridgeObjects === null, window.appReady === true]") == [True, False]
    finally:
        bottega_app.dispose_view(view)
