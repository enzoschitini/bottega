import http.server
import threading

import pytest
from PySide6 import QtWebChannel  # noqa: F401  (registers the resource)
from PySide6.QtCore import QCoreApplication, QFile, QIODevice, Qt, QUrl

from helpers import wait_until

import bottega.__main__ as main_module
from bottega import web
from bottega.paths import UI_DIR, default_data_dir


def test_data_dir_follows_environment(data_dir):
    assert default_data_dir() == data_dir.resolve()


def test_default_data_dir_is_inside_the_project(monkeypatch):
    monkeypatch.delenv("BOTTEGA_DATA_DIR")
    assert default_data_dir() == UI_DIR.parent.parent / "data"


def test_the_interface_is_served_by_its_own_scheme(page, js):
    assert js("location.href") == "app://ui/index.html"
    assert js("isSecureContext") is True  # needed for crypto.randomUUID and the clipboard
    assert js("typeof QWebChannel") == "function"


def test_the_channel_script_is_the_one_of_the_installed_qt():
    resource = QFile(":/qtwebchannel/qwebchannel.js")
    assert resource.open(QIODevice.OpenModeFlag.ReadOnly)
    vendored = (UI_DIR / "vendor" / "qtwebchannel" / "qwebchannel.js").read_bytes()
    assert vendored.replace(b"\r\n", b"\n") == bytes(resource.readAll()).replace(b"\r\n", b"\n")


def test_the_content_policy_allows_no_eval_and_no_files(page, js):
    policy = (UI_DIR / "index.html").read_text(encoding="utf-8")
    assert "unsafe-eval" not in policy and "file:" not in policy
    # Asked from a task of the page: what runJavaScript itself runs is not held to the policy.
    assert js("""new Promise(done => setTimeout(() => {
        try { new Function('return 1')(); done('ran'); } catch (e) { done(e.name); } }))""") == "EvalError"


@pytest.mark.parametrize("url", [
    "app://ui/../window.py", "app://ui/%2e%2e/window.py", "app://ui/..%2Fwindow.py",
    "app://ui/..%5Cwindow.py", "app://ui/C:/Windows/win.ini", "app://ui/%5C%5Cserver%5Cshare",
    "app://ui/css", "app://ui/missing.js", "app://other/index.html", "file:///C:/Windows/win.ini",
])
def test_the_handler_reads_only_the_interface_folder(url):
    assert web.ui_file(QUrl(url)) is None


def test_the_handler_finds_the_interface_files():
    assert web.ui_file(QUrl("app://ui/js/main.js")) == UI_DIR / "js" / "main.js"


def test_remote_navigation_is_blocked(page, js):
    js("location.href = 'https://example.com'")
    wait_until(lambda: page.url().scheme() != "app", 1)
    assert page.url().scheme() == "app"


def test_files_cannot_be_reached_from_the_page(page, js, tmp_path):
    outside = tmp_path / "outside.html"
    outside.write_text("<title>outside</title>")
    js(f"location.href = '{outside.as_uri()}'")
    wait_until(lambda: page.url().fileName() != "index.html", 1)
    assert page.url().toString() == "app://ui/index.html"
    image = tmp_path / "x.svg"
    image.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>')
    assert js(LOAD_IMAGE % image.as_uri()) == "blocked"


LOAD_IMAGE = """new Promise(done => {
    const img = document.createElement('img');
    img.onload = () => done('loaded');
    img.onerror = () => done('blocked');
    img.src = '%s';
    document.body.append(img);
})"""


@pytest.fixture
def server():
    """A local server that records what reaches it."""
    hits = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            self.send_response(200)
            self.send_header("Content-Type", "image/svg+xml")
            self.end_headers()
            self.wfile.write(b'<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>')

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    server.hits = hits
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def test_remote_resources_are_blocked(page, js, server):
    assert js(LOAD_IMAGE % f"http://127.0.0.1:{server.server_port}/x.svg") == "blocked"
    assert server.hits == []


def test_the_request_interceptor_blocks_without_the_content_policy(qtbot, monkeypatch, tmp_path, server):
    """A page with no policy of its own: only the interceptor stands between it and the server."""
    remote = f"http://127.0.0.1:{server.server_port}/x.svg"
    (tmp_path / "index.html").write_text(
        f"<title>waiting</title><img src='{remote}' onload=\"document.title='loaded'\" "
        "onerror=\"document.title='blocked'\">", encoding="utf-8")
    monkeypatch.setattr(web, "UI_DIR", tmp_path.resolve())
    view = web.locked_down_view()
    try:
        view.load(web.START_URL)
        assert wait_until(lambda: view.title() in ("loaded", "blocked"), 20), view.title()
        assert view.title() == "blocked" and server.hits == []
    finally:
        view.deleteLater()


def test_new_windows_are_refused(page, js):
    assert js("window.open('https://example.com') === null") is True


def test_profile_keeps_nothing_on_disk(page):
    assert page.page().profile().isOffTheRecord()


def test_refuses_to_run_as_admin(monkeypatch):
    monkeypatch.setattr(main_module, "is_elevated", lambda: True)
    monkeypatch.setattr(main_module, "show_admin_warning", lambda: None)
    monkeypatch.setattr(main_module, "run", lambda: (_ for _ in ()).throw(AssertionError("opened")))
    assert main_module.main() == 1


def test_runs_when_not_elevated(monkeypatch):
    monkeypatch.setattr(main_module, "is_elevated", lambda: False)
    monkeypatch.setattr(main_module, "run", lambda: 0)
    assert main_module.main() == 0


def test_admin_warning_speaks_the_three_languages():
    for text in ("administrator", "amministratore", "administrador"):
        assert text in main_module.ADMIN_WARNING


def test_qt_keeps_no_shader_cache_outside_the_data_folder(qapp):
    # Without this Qt writes %LOCALAPPDATA%\<app>\cache\qtpipelinecache-*.
    assert QCoreApplication.testAttribute(Qt.ApplicationAttribute.AA_DisableShaderDiskCache)
