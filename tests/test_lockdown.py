from PySide6.QtCore import QCoreApplication, Qt

from helpers import wait_until

import bottega.__main__ as main_module
from bottega.paths import UI_DIR, default_data_dir


def test_data_dir_follows_environment(data_dir):
    assert default_data_dir() == data_dir.resolve()


def test_default_data_dir_is_inside_the_project(monkeypatch):
    monkeypatch.delenv("BOTTEGA_DATA_DIR")
    assert default_data_dir() == UI_DIR.parent.parent / "data"


def test_remote_navigation_is_blocked(page, js):
    js("location.href = 'https://example.com'")
    wait_until(lambda: page.url().scheme() != "file", 1)
    assert page.url().scheme() == "file"


def test_navigation_to_files_outside_the_interface_is_blocked(page, js, tmp_path):
    # Subresources cannot be filtered this way: Qt does not intercept file: loads.
    outside = tmp_path / "outside.html"
    outside.write_text("<title>outside</title>")
    js(f"location.href = '{outside.as_uri()}'")
    wait_until(lambda: page.url().fileName() != "index.html", 1)
    assert page.url().fileName() == "index.html"


def test_remote_resources_are_blocked(page, js):
    script = """new Promise(done => {
        const img = document.createElement('img');
        img.onload = () => done('loaded');
        img.onerror = () => done('blocked');
        img.src = 'http://127.0.0.1:%d/x.png';
        document.body.append(img);
    })"""
    import http.server
    import threading

    hits = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        assert js(script % server.server_port) == "blocked"
        assert hits == []
    finally:
        server.shutdown()
        server.server_close()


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
