import json

import pytest

from helpers import free_port, wait_until
from test_http import serve

TAB = "tabOf('r').element"


@pytest.fixture
def server():
    server = serve()
    yield server
    server.close()


def seed(js, base, url="{{base}}/users", port=None, method="GET"):
    """One project with one request (``r``) and one server command (``c``), request tab open."""
    project = {"id": "p", "name": "Proj", "path": "C:/", "base": base, "open": True, "folders": [],
               "commands": [{"id": "c", "name": "API", "cmd": "serve", "shell": "CMD", "sub": "",
                             "port": port, "fav": False, "folder": None}],
               "requests": [{"id": "r", "name": "Users", "method": method, "url": url,
                             "headers": "", "body": "", "folder": None}]}
    js(f"state.data.projects = [{json.dumps(project)}]; render(); openItem('r')")


def find(js, selector, expression="textContent"):
    return js(f"{TAB}.querySelector({selector!r})?.{expression}")


def click(js, selector):
    js(f"{TAB}.querySelector({selector!r}).click()")


def edit(js, selector, value, event="input"):
    js(f"{{ const f = {TAB}.querySelector({selector!r}); f.value = {json.dumps(value)};"
       f" f.dispatchEvent(new Event({event!r})) }}")


def response_text(js):
    return find(js, ".res pre")


def wait_response(js):
    assert wait_until(lambda: js("tabOf('r').state") in ("done", "fail"), 15), js(f"{TAB}.textContent")


def test_sends_and_shows_the_response(js, server):
    seed(js, server.url)
    assert find(js, ".res").startswith("Send the request")
    click(js, ".send")
    wait_response(js)
    assert "Dante" in response_text(js)
    assert find(js, ".res .ok-text") == "200 OK"
    assert "ms" in find(js, ".res-head") and "bytes" in find(js, ".res-head")
    assert js("$('statusL').textContent") == "Response 200"
    click(js, ".res .seg button:nth-child(2)")
    assert "content-type: application/json" in response_text(js).lower()


def test_response_html_is_shown_as_text(js, server):
    seed(js, server.url, "{{base}}/html")
    click(js, ".send")
    wait_response(js)
    assert js("document.getElementById('x')") is None
    assert "<img id=x" in response_text(js)


def test_error_statuses_and_failures(js, server):
    seed(js, server.url, "{{base}}/missing")
    click(js, ".send")
    wait_response(js)
    assert js("tabOf('r').state") == "fail"
    assert find(js, ".res .err-text") == "404 Not Found"
    edit(js, "input.url", "nothing like a url")
    click(js, ".send")
    assert wait_until(lambda: "Request failed" in find(js, ".res"), 10)
    assert js("$('statusL').textContent") == "No response"


def test_big_response_says_it_was_cut(js, server):
    seed(js, server.url, "{{base}}/big")
    click(js, ".send")
    wait_response(js)
    assert "Response cut at 2 MB." in find(js, ".res-head")


def test_edits_are_kept_and_sent(js, server):
    seed(js, "http://127.0.0.1:1", "{{base}}/x")
    edit(js, "input.title", "Create user")
    edit(js, "select", "POST", "change")
    edit(js, "input.base", server.url)
    edit(js, "textarea.headers", "X-Test: yes")
    edit(js, "textarea.body", '{"name": "Virgilio"}')
    request = js("state.data.projects[0].requests[0]")
    assert (request["name"], request["method"], request["body"]) == ("Create user", "POST", '{"name": "Virgilio"}')
    assert js("state.data.projects[0].base") == server.url
    assert js("$('cmdline').textContent") == f"POST {server.url}/x"
    js("tabOf('r').element.querySelector('input.url').dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter'}))")
    wait_response(js)
    assert "Virgilio" in response_text(js) and "x-test" in response_text(js)


def test_headers_body_and_curl_panes(js):
    seed(js, "http://127.0.0.1:8000", method="DELETE")
    hidden = f"[...{TAB}.querySelectorAll('.req textarea')].map(f => f.hidden)"
    assert js(hidden) == [False, True, True]
    click(js, ".req .seg button:nth-child(2)")
    assert js(hidden) == [True, False, True]
    click(js, ".req .seg button:nth-child(3)")
    assert js(hidden) == [True, True, False]
    assert wait_until(lambda: find(js, "textarea.curl", "value") == "curl -X DELETE 'http://127.0.0.1:8000/users'")
    assert find(js, ".req .seg button:nth-child(4)") == "Copy"


def test_pasting_a_curl_fills_the_request(js):
    seed(js, "http://127.0.0.1:8000")
    paste = """(text => { const data = new DataTransfer(); data.setData('text', text);
        const e = new ClipboardEvent('paste', {clipboardData: data, cancelable: true});
        tabOf('r').element.querySelector('input.url').dispatchEvent(e); return e.defaultPrevented; })"""
    assert js(f"{paste}('http://127.0.0.1/plain')") is False
    curl = "curl -X PUT 'http://127.0.0.1:9/a' \\\n -H 'A: 1' -d 'x=1'"
    assert js(f"{paste}({json.dumps(curl)})") is True
    assert wait_until(lambda: find(js, "input.url", "value") == "http://127.0.0.1:9/a")
    request = js("state.data.projects[0].requests[0]")
    assert [request[k] for k in ("method", "url", "headers", "body")] == ["PUT", "http://127.0.0.1:9/a", "A: 1", "x=1"]
    assert find(js, "select", "value") == "PUT" and find(js, "textarea.body", "value") == "x=1"


def test_delete_asks_first(js):
    seed(js, "http://127.0.0.1:8000")
    js("window.confirm = () => false")
    click(js, ".req .delete")
    assert js("state.data.projects[0].requests.length") == 1
    js("window.confirm = () => true")
    click(js, ".req .delete")
    assert js("[state.data.projects[0].requests.length, tabs.length]") == [0, 0]


def test_offers_to_run_the_server(js):
    port = free_port()
    seed(js, f"http://127.0.0.1:{port}", port=port)
    click(js, ".send")
    wait_response(js)
    assert str(port) in find(js, ".res .err-text")
    assert find(js, ".res button.solid") == 'Run "API" and send again'


def test_no_offer_without_a_command_on_that_port(js):
    port = free_port()
    seed(js, f"http://127.0.0.1:{port}", port=None)
    click(js, ".send")
    wait_response(js)
    assert str(port) in find(js, ".res .err-text")
    assert find(js, ".res button.solid") == "Copy error for AI"  # no offer to run anything


# The terminal front is developed apart: a stand-in for startProcess is enough here.
FAKE_START = """window.started = []; startProcess = (tab, command) => {
    started.push([tab.id, command]); tab.state = 'run'; render(); }"""


def test_runs_the_server_and_sends_again(js):
    port = free_port()
    seed(js, f"http://127.0.0.1:{port}", port=port)
    js(FAKE_START)
    click(js, ".send")
    wait_response(js)
    click(js, ".res button.solid")
    assert wait_until(lambda: js("started") == [["c", "serve"]])
    assert wait_until(lambda: js("[active, tabOf('r').state]") == ["r", "run"])
    server = serve(port)  # the "command" is now listening
    try:
        assert wait_until(lambda: js("tabOf('r').state") == "done", 15), js(f"{TAB}.textContent")
        assert "Dante" in response_text(js)
    finally:
        server.close()


def test_a_running_command_is_not_restarted(js):
    port = free_port()
    seed(js, f"http://127.0.0.1:{port}", port=port)
    js(FAKE_START)
    js("runCommand('c'); openItem('r')")
    click(js, ".send")
    wait_response(js)
    click(js, ".res button.solid")
    assert wait_until(lambda: js("tabOf('r').state") == "run")
    assert js("started.length") == 1
    server = serve(port)
    try:
        assert wait_until(lambda: js("tabOf('r').state") == "done", 15)
    finally:
        server.close()


def test_offer_returns_when_the_port_never_opens(js):
    port = free_port()
    seed(js, f"http://127.0.0.1:{port}", port=port)
    js(FAKE_START)
    js("PORT_TIMEOUT_MS = 300")
    click(js, ".send")
    wait_response(js)
    click(js, ".res button.solid")
    assert wait_until(lambda: js("[tabOf('r').state, started.length]") == ["fail", 1])
    assert find(js, ".res button.solid") is not None


def test_texts_follow_the_language(js):
    seed(js, "http://127.0.0.1:8000")
    js("state.data.settings.lang = 'pt'; applySettings(); render()")
    assert find(js, ".send") == "Enviar" and find(js, ".req .delete") == "Excluir"
    assert find(js, ".res").startswith("Envie")
    assert find(js, "input.url", "placeholder") == "URL, ou cole um curl aqui"


def test_send_is_ignored_while_running(js, server):
    seed(js, server.url, "{{base}}/slow")
    js("window.sends = 0; const send = api.http.send; api.http.send = (...a) => { sends++; return send(...a); }")
    click(js, ".send")
    assert find(js, ".send", "disabled") is True
    js("restartCommand('r'); views.request.submit(tabOf('r'))")
    wait_response(js)
    assert js("sends") == 1
    assert find(js, ".send", "disabled") is False


@pytest.mark.parametrize("selector, value", [("input.url", "{{base}}/other"), ("input.base", "http://127.0.0.1:1"),
                                             ("textarea.body", "x")])
def test_editing_cancels_the_wait_for_the_port(js, selector, value):
    port = free_port()
    seed(js, f"http://127.0.0.1:{port}", port=port)
    js(FAKE_START)
    js("window.sends = 0; const send = api.http.send; api.http.send = (...a) => { sends++; return send(...a); }")
    click(js, ".send")
    wait_response(js)
    click(js, ".res button.solid")
    assert wait_until(lambda: js("tabOf('r').state") == "run")
    edit(js, selector, value)
    assert js("tabOf('r').state") == "idle"
    server = serve(port)
    try:
        js("new Promise(done => setTimeout(done, 1000))")
        assert js("[sends, tabOf('r').state]") == [1, "idle"]
    finally:
        server.close()


def test_a_refused_curl_leaves_the_request_alone(js):
    seed(js, "http://127.0.0.1:8000")
    js("""{ const data = new DataTransfer(); data.setData('text', 'curl --what 1 http://x');
        tabOf('r').element.querySelector('input.url')
          .dispatchEvent(new ClipboardEvent('paste', {clipboardData: data, cancelable: true})) }""")
    assert wait_until(lambda: js("$('notice').hidden") is False)
    assert js("$('notice').textContent") == "Could not read this curl command."
    assert js("state.data.projects[0].requests[0].url") == "{{base}}/users"


def test_binary_body_is_not_printed(js, server):
    seed(js, server.url, "{{base}}/png")
    click(js, ".send")
    wait_response(js)
    assert response_text(js) == "binary, 11 bytes"


def test_long_body_shows_only_a_preview(js, server):
    seed(js, server.url, "{{base}}/big")
    click(js, ".send")
    wait_response(js)
    assert js(f"{TAB}.querySelector('.res pre').textContent.length") == 100000
    assert "first 100000 characters" in find(js, ".res-head")


def test_head_is_a_choice(js):
    seed(js, "http://127.0.0.1:8000", method="HEAD")
    assert find(js, "select", "value") == "HEAD"
