"""The application put together: single instance, saving on quit, data buttons and warnings."""

import json

import pytest
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QFileDialog, QSystemTrayIcon

from bottega import app as bottega_app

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
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(target), ""))
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (str(target), ""))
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
