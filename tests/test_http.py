import gzip
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
import shiboken6

from bottega.bridges.http import POOL, HttpBridge
from bottega.core import http
from bottega.core.http import send, wait_port
from helpers import free_port, wait_until


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body, headers=()):
        self.send_response(status)
        for name, value in headers:
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/users":
            self.reply(200, b'[{"name": "Dante"}]', [("Content-Type", "application/json")])
        elif self.path == "/html":
            self.reply(200, b"<img id=x src=y>", [("Content-Type", "text/html")])
        elif self.path == "/big":
            self.reply(200, b"a" * (http.MAX_BODY + 100))
        elif self.path == "/gzip":
            self.reply(200, gzip.compress("città".encode()), [("Content-Encoding", "gzip")])
        elif self.path == "/redirect":
            self.reply(307, b"", [("Location", "/users")])
        elif self.path == "/slow":
            time.sleep(1)
            self.reply(200, b"late")
        else:
            self.reply(404, b"nope")

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        echo = {"method": self.command, "body": body.decode(),
                "headers": [[k.lower(), v.encode("latin-1").decode()] for k, v in self.headers.items()]}
        self.reply(201, json.dumps(echo).encode(), [("Content-Type", "application/json")])

    do_PUT = do_PATCH = do_DELETE = do_POST

    def log_message(self, *args):
        pass


def serve(port=0):
    """A server on 127.0.0.1 running in a thread; call ``close()`` when done."""
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    server.url = f"http://127.0.0.1:{server.server_address[1]}"
    server.close = lambda: (server.shutdown(), server.server_close())
    return server


@pytest.fixture
def server():
    server = serve()
    yield server
    server.close()


def req(url, method="GET", headers="", body=""):
    return {"method": method, "url": url, "headers": headers, "body": body}


def test_status_body_and_base(server):
    r = send(req("{{base}}/users"), server.url)
    assert r["status"] == 200 and "Dante" in r["body"]
    assert r["reason"] == "OK" and r["size"] == len(r["body"]) and r["ms"] >= 0
    assert "content-type: application/json" in r["headers"].lower()
    assert r["truncated"] is False


def test_sends_method_headers_and_body(server):
    headers = "Authorization: Bearer abc\n\nX-Name: città\nX-Twice: 1\nX-Twice: 2"
    r = send(req("{{base}}/x", "PATCH", headers, '{"n": "è"}'), server.url)
    echo = json.loads(r["body"])
    assert r["status"] == 201
    assert echo["method"] == "PATCH" and echo["body"] == '{"n": "è"}'
    for pair in (["authorization", "Bearer abc"], ["x-name", "città"], ["x-twice", "1"], ["x-twice", "2"]):
        assert pair in echo["headers"]


def test_error_status_is_a_response(server):
    assert send(req(server.url + "/missing"), "")["status"] == 404


def test_compressed_body_and_redirect(server):
    assert send(req(server.url + "/gzip"), "")["body"] == "città"
    assert send(req(server.url + "/redirect"), "")["status"] == 200


def test_big_body_is_cut(server):
    r = send(req(server.url + "/big"), "")
    assert r["truncated"] is True
    assert len(r["body"]) == http.MAX_BODY == 2 * 1024 * 1024
    assert r["size"] == http.MAX_BODY + 100


def test_timeout(server):
    r = send(req(server.url + "/slow"), "", timeout=0.2)
    assert r["error"] and r["port"] is None


def test_refused_local_port():
    port = free_port()
    assert send(req(f"http://127.0.0.1:{port}/"), "")["port"] == port
    assert send(req(f"localhost:{port}/"), "")["port"] == port


@pytest.mark.parametrize("url", ["isto não é url", "", "ftp://127.0.0.1/x", "file:///c:/x", "http://"])
def test_invalid_url_returns_error(url):
    r = send(req(url), "")
    assert r["error"] and r["port"] is None


def test_invalid_header_returns_error(server):
    assert "error" in send(req(server.url + "/users", headers="Bad Name: x"), "")


def test_wait_port_times_out():
    start = time.monotonic()
    assert wait_port(free_port(), timeout=0.3) is False
    assert time.monotonic() - start < 2


def test_wait_port_sees_a_server_that_starts_later():
    port = free_port()
    servers = []
    timer = threading.Timer(0.5, lambda: servers.append(serve(port)))
    timer.start()
    try:
        assert wait_port(port, timeout=10) is True
    finally:
        timer.join()
        for server in servers:
            server.close()


def test_wait_port_can_be_cancelled():
    cancelled = threading.Event()
    cancelled.set()
    assert wait_port(free_port(), timeout=30, cancelled=cancelled) is False


# The bridge: the work runs in a thread pool and comes back as signals.


def test_bridge_sends_without_blocking(qtbot, server):
    bridge = HttpBridge()
    answers = []
    bridge.response.connect(lambda rid, text: answers.append((rid, json.loads(text))))
    start = time.monotonic()
    bridge.send("r1", json.dumps({**req("{{base}}/slow"), "base": server.url}))
    assert time.monotonic() - start < 0.5 and not answers
    assert wait_until(lambda: answers)
    assert answers[0][0] == "r1" and answers[0][1]["body"] == "late"


def test_bridge_waits_for_a_port(qtbot, server):
    bridge = HttpBridge()
    ready = []
    bridge.portReady.connect(lambda rid, ok: ready.append((rid, ok)))
    bridge.waitPort("up", server.server_address[1], 5000)
    bridge.waitPort("down", free_port(), 100)
    assert wait_until(lambda: len(ready) == 2)
    assert sorted(ready) == [("down", False), ("up", True)]


def test_bridge_curl_slots():
    bridge = HttpBridge()
    text = bridge.toCurl(json.dumps({**req("{{base}}/a"), "base": "http://127.0.0.1:1"}))
    assert text == "curl -X GET 'http://127.0.0.1:1/a'"
    assert json.loads(bridge.fromCurl(text))["url"] == "http://127.0.0.1:1/a"
    assert bridge.fromCurl("rm -rf /") == ""


def test_closing_the_window_ends_port_waits(qtbot):
    bridge = HttpBridge()
    bridge.waitPort("x", free_port(), 30000)
    start = time.monotonic()
    shiboken6.delete(bridge)
    assert wait_until(lambda: POOL.activeThreadCount() == 0, 5)
    assert time.monotonic() - start < 3
