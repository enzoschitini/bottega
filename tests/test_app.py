"""The application put together: single instance, saving on quit, data buttons and warnings."""

import json
import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QSystemTrayIcon

from bottega import app as bottega_app
from bottega import dialogs
from bottega.core.terminal import win32

from helpers import page_is_ready, run_js, wait_until


@pytest.fixture(autouse=True)
def tray_available(monkeypatch):
    """The offscreen platform has no system tray; Windows does."""
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True))


@pytest.fixture
def start(qtbot, data_dir):
    """The window as ``run`` opens it."""
    views = []

    def _start():
        view = bottega_app.start(data_dir)
        if view is not None:
            views.append(view)
            assert wait_until(lambda: page_is_ready(view), 20), view.page().console
        return view

    yield _start
    for view in views:
        bottega_app.dispose_view(view)


def saved(data_dir):
    path = data_dir / "data.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def test_a_second_start_brings_the_first_window_back(start):
    view = start()
    view.hide()
    assert start() is None
    assert wait_until(view.isVisible, 10)


def press_alt_f4(view, controller):
    controller.on_close = "quit"
    view.close()


def quit_from_the_tray(view, controller):
    controller._quit_action.trigger()


@pytest.mark.parametrize("leave", [press_alt_f4, quit_from_the_tray])
def test_a_change_made_just_before_quitting_is_saved(start, data_dir, leave):
    view = start()
    controller = view.bridges["windowApi"].controller
    at_quit = []
    controller._quit_app = lambda: at_quit.append(saved(data_dir))
    run_js(view, "state.data.settings.size = '17'; save()")
    assert saved(data_dir) is None  # still waiting for its 300 ms
    leave(view, controller)
    assert wait_until(lambda: at_quit, 5)
    assert at_quit[0]["settings"]["size"] == "17"


def open_settings(js):
    js("window.confirm = () => true; openSettings()")


def test_export_and_import_buttons(js, tmp_path, monkeypatch):
    target = tmp_path / "exported.json"
    monkeypatch.setattr(dialogs, "save_file", lambda *a: str(target))
    monkeypatch.setattr(dialogs, "open_file", lambda *a: str(target))
    js("""state.data.projects = [{id:'p', name:'Kept', path:'C:/', base:'', open:true,
        folders:[], commands:[], requests:[]}]; save()""")
    open_settings(js)
    js("document.querySelector('#setDialog [data-do=exportData]').click()")
    assert wait_until(lambda: target.exists(), 10)
    assert json.loads(target.read_text(encoding="utf-8"))["projects"][0]["name"] == "Kept"
    js("state.data.projects = []; save()")
    js("document.querySelector('#setDialog [data-do=importData]').click()")
    assert wait_until(lambda: js("state.data.projects[0]?.name") == "Kept", 10)
    assert js("$('setDialog').open") is False


def test_the_data_buttons_are_translated(js):
    open_settings(js)
    js("state.data.settings.lang = 'pt'; applySettings()")
    assert js("Array.from(document.querySelectorAll('#setDialog [data-do]'), b => b.textContent)") == [
        "Exportar dados", "Importar dados"]


@pytest.mark.parametrize("damaged", [["data.json"], ["data.json", "data.json.bak"], ["data.json.bak"]])
def test_damaged_data_with_no_usable_backup_is_announced(request, data_dir, damaged):
    data_dir.mkdir()
    for name in damaged:
        (data_dir / name).write_text("{ half", encoding="utf-8")
    js = request.getfixturevalue("js")
    assert js("$('notice').hidden") is False
    assert "no backup could be restored" in js("$('notice').textContent")
    assert list(data_dir.glob("*.corrupt-*"))


def test_a_first_run_announces_nothing(js):
    assert js("$('notice').hidden") is True


# --- the red button ends the whole process -------------------------------------------------

# Runs the real entry point; once the page is ready it opens a terminal and a command, leaves a
# request waiting for an answer that never comes, and clicks the red button.
LAUNCHER = """
import json, sys
from pathlib import Path
from PySide6.QtCore import QTimer
from bottega import app
from bottega.__main__ import main

project, url, flag = sys.argv[1:4]
start = app.start

def started(data_dir):
    view = start(data_dir)
    run = view.page().runJavaScript
    bridges = view.bridges

    def when_ready(ready):
        if ready is not True:
            QTimer.singleShot(50, poll)
            return
        manager = bridges["terminal"].manager
        manager.start("shell", "CMD", project)
        manager.start("command", "CMD", project, "ping -n 120 127.0.0.1 >nul")
        bridges["http"].send("r", json.dumps({"method": "GET", "url": url, "headers": "", "body": ""}))
        bridges["system"].stats()
        bridges["system"].keepAwake(True)
        QTimer.singleShot(500, click)

    def click():
        Path(flag).write_text("ready")
        wait()

    def wait():  # until the test has noted the child processes
        if Path(flag).exists():
            QTimer.singleShot(50, wait)
        else:
            run("document.querySelector('[data-do=close]').click()")

    def poll():
        run("window.appReady === true", 0, when_ready)

    poll()
    return view

app.start = started
sys.exit(main())
"""


def descendants(pid):
    found, parents = [], [pid]
    processes = win32._processes()
    while parents:
        parent = parents.pop()
        children = [child for child, of in processes if of == parent and child not in found]
        found += children
        parents += children
    return found


def test_the_red_button_ends_the_process_and_everything_it_started(tmp_path, data_dir):
    project = tmp_path / "project"
    project.mkdir()
    flag = tmp_path / "ready"
    silent = socket.socket()  # accepts and never answers
    silent.bind(("127.0.0.1", 0))
    silent.listen()
    url = f"http://127.0.0.1:{silent.getsockname()[1]}/"
    root = Path(__file__).resolve().parent.parent
    env = {**os.environ, "BOTTEGA_DATA_DIR": str(data_dir), "PYTHONPATH": str(root)}
    log = tmp_path / "app.log"
    handles = {}
    with silent, log.open("w") as output:
        process = subprocess.Popen(
            [sys.executable, "-c", LAUNCHER, str(project), url, str(flag)],
            cwd=root, env=env, stdout=output, stderr=subprocess.STDOUT)
        try:
            assert wait_until(lambda: flag.exists() or process.poll() is not None, 40), log.read_text()
            assert process.poll() is None, log.read_text()
            # handles held from here on: a process number cannot be reused under them
            handles = {pid: win32.open_process(pid) for pid in descendants(process.pid)}
            handles = {pid: handle for pid, handle in handles.items() if handle}
            assert len(handles) >= 3, handles  # web engine, shell, command
            flag.unlink()
            assert wait_until(lambda: process.poll() is not None, 20), (
                f"still running: {log.read_text()}")
            assert process.returncode == 0, log.read_text()

            def alive():
                return [pid for pid, handle in handles.items() if not win32.has_exited(handle)]

            assert wait_until(lambda: not alive(), 10), f"left behind: {alive()}"
        finally:
            # only what this test started, through the handles it opened
            for handle in handles.values():
                if not win32.has_exited(handle):
                    win32.terminate_process(handle)
                win32.close(handle)
            if process.poll() is None:
                process.kill()
