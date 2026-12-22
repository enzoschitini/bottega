def test_bridges_registered(js):
    assert js("Object.keys(api).sort()") == ["http", "store", "terminal", "windowApi"]


def test_store_load_returns_empty_data(js):
    assert js("api.store.load().then(r => r.data.projects)") == []


def test_compound_values_travel_as_objects(js):
    assert isinstance(js("api.terminal.shells()"), list)
    assert js("api.http.fromCurl('not a curl')") is None


def test_every_slot_and_signal_of_the_contract_exists(js):
    contract = {
        "terminal": ["start", "write", "resize", "kill", "shells", "output", "exited"],
        "store": ["load", "save", "exportData", "importData", "pickFolder"],
        "http": ["send", "waitPort", "toCurl", "fromCurl", "response", "portReady"],
        "windowApi": ["minimize", "close", "toggleMaximize", "startDrag", "startResize",
                      "applySettings", "quit"],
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
