"""Findings of the final review: keys, saving, dialogs, plain text, links and import."""

import json
import os
import sys
import time

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox, QSystemTrayIcon

from bottega import app as bottega_app
from bottega.core import secrets
from bottega.window import WindowController

from helpers import page_is_ready, run_js, wait_until


# --- Enter in the search and in the side bar must not reach the program -------------------------

WAITER = """
print("ready", flush=True)
input()
open("got.txt", "w").write("got")
"""


def press(page, key=Qt.Key.Key_Return):
    page.activateWindow()
    page.setFocus()
    QTest.keyClick(page.focusProxy(), key)


@pytest.fixture
def waiting(js, tmp_path):
    """A running command that writes got.txt as soon as it receives a line."""
    (tmp_path / "wait.py").write_text(WAITER, encoding="utf-8")
    data = {"id": "p", "name": "Proj", "path": str(tmp_path), "base": "", "open": True, "folders": [],
            "requests": [], "commands": [{"id": "c", "name": "waiter", "cmd": f'"{sys.executable}" wait.py',
                                          "shell": "CMD", "sub": "", "port": None, "fav": False, "folder": None}]}
    js(f"state.data.projects = [{json.dumps(data)}]; render(); runCommand('c')")
    assert wait_until(lambda: "ready" in js("terminalText('c')"), 20), js("terminalText('c')")
    js("go(null); document.activeElement.blur()")
    return tmp_path / "got.txt"


def check_opened_without_typing(js, page, got):
    assert wait_until(lambda: js("active") == "c", 5)
    QTest.qWait(1500)
    assert not got.exists(), "the Enter that opened the tab was typed into the program"
    press(page)  # the same kind of key, meant for the program, does arrive
    assert wait_until(got.exists, 10), js("terminalText('c')")


def test_enter_in_the_search_is_not_typed_into_the_program(js, page, waiting):
    js("actions.search(); $('q').value = 'waiter'; results(); $('q').focus()")
    press(page)
    check_opened_without_typing(js, page, waiting)


def test_enter_on_a_search_result_is_not_typed_into_the_program(js, page, waiting):
    js("actions.search(); $('results').querySelector('.row').focus()")
    press(page)
    check_opened_without_typing(js, page, waiting)


def test_enter_in_the_side_bar_is_not_typed_into_the_program(js, page, waiting):
    js("document.querySelector('#tree .row.cmd').focus()")
    press(page)
    check_opened_without_typing(js, page, waiting)


# --- a failed save -------------------------------------------------------------------------------

FAILING_SAVE = """window.failures = %d; window.realSave = api.store.save; window.attempts = 0;
    api.store.save = data => { attempts++; return failures-- > 0 ? Promise.resolve('save_failed') : realSave(data); };
    0"""


def saved_size(data_dir):
    path = data_dir / "data.json"
    return json.loads(path.read_text(encoding="utf-8"))["settings"]["size"] if path.exists() else None


def test_a_failed_save_is_tried_again(js, data_dir):
    js(FAILING_SAVE % 2)
    js("SAVE_RETRY_MS = 100; state.data.settings.size = '17'; save()")
    assert wait_until(lambda: saved_size(data_dir) == "17", 10)
    assert js("attempts") == 3


def test_flush_saves_again_what_failed(js, data_dir):
    js(FAILING_SAVE % 1)
    js("SAVE_RETRY_MS = 600000; state.data.settings.size = '17'; save()")
    assert js("flushSave()") == "save_failed"
    assert js("$('notice').textContent") == "Could not save your data."
    assert js("flushSave()") == ""
    assert saved_size(data_dir) == "17"
    assert js("flushSave(); attempts") == 2  # nothing left to write


@pytest.mark.parametrize("action", ["exportData", "importData"])
def test_data_is_not_exported_or_replaced_while_it_cannot_be_saved(js, action):
    js(FAILING_SAVE % 99)
    js("window.confirm = () => true; window.called = false;"
       f"api.store.{action} = () => {{ called = true; return Promise.resolve(''); }};"
       "SAVE_RETRY_MS = 600000; save()")
    js(f"actions.{action}()")
    assert js("called") is False


def test_replacing_the_file_is_retried(tmp_path, monkeypatch):
    real, failures = os.replace, [PermissionError("busy"), PermissionError("busy")]

    def replace(source, target):
        if failures:
            raise failures.pop()
        real(source, target)

    monkeypatch.setattr(secrets.os, "replace", replace)
    secrets.atomic_write(tmp_path / "f", b"x")
    assert (tmp_path / "f").read_bytes() == b"x" and not failures


def test_replacing_the_file_gives_up(tmp_path, monkeypatch):
    def replace(source, target):
        raise PermissionError("busy")

    monkeypatch.setattr(secrets.os, "replace", replace)
    with pytest.raises(PermissionError):
        secrets.atomic_write(tmp_path / "f", b"x")
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("answer", [False, True])
def test_quitting_with_unsaved_changes_asks_first(qtbot, data_dir, monkeypatch, answer):
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True))
    view = bottega_app.start(data_dir)
    try:
        assert wait_until(lambda: page_is_ready(view), 20)
        controller = view.bridges["windowApi"].controller
        quits, asked = [], []
        controller._quit_app = lambda: quits.append(True)
        controller.confirm_unsaved = lambda: asked.append(True) or answer

        def refuse(data):
            raise OSError("disk full")

        real = view.bridges["store"].store.save
        view.bridges["store"].store.save = refuse
        run_js(view, "state.data.settings.size = '17'; save()")
        controller.quit()
        assert wait_until(lambda: asked, 10)
        QTest.qWait(1300)  # longer than the time the page is given
        assert len(asked) == 1
        assert bool(quits) is answer
        if not answer:  # nothing was lost: once the disk is back, quitting saves and leaves
            view.bridges["store"].store.save = real
            controller.quit()
            assert wait_until(lambda: quits, 10)
            assert saved_size(data_dir) == "17" and len(asked) == 1
    finally:
        bottega_app.dispose_view(view)


def test_the_unsaved_warning_is_a_translated_question(qtbot, data_dir, monkeypatch):
    from PySide6.QtWidgets import QWidget

    view = QWidget()
    qtbot.addWidget(view)
    controller = WindowController(view, None, data_dir=data_dir, quit_app=lambda: None)
    controller.apply_settings({"lang": "pt"})
    seen = []
    monkeypatch.setattr(QMessageBox, "exec", lambda box: seen.append(box.text()) or QMessageBox.StandardButton.No)
    assert controller.confirm_unsaved() is False
    assert "salvar" in seen[0]
    controller.tray.hide()


# --- plain text, links, import ---------------------------------------------------------------------


def test_the_confirm_dialog_shows_plain_text(js, monkeypatch):
    seen = []

    def answer(box):
        seen.append((box.textFormat(), box.text()))
        return QMessageBox.StandardButton.Yes

    monkeypatch.setattr(QMessageBox, "exec", answer)
    assert js("confirm('<b>bold</b>')") is True
    assert seen == [(Qt.TextFormat.PlainText, "<b>bold</b>")]


def test_links_printed_by_a_program_do_nothing(js):
    js("newSession = null; state.data.projects = [{id:'p', name:'P', path:'C:/', base:'', open:true, folders:[],"
       "requests:[], commands:[{id:'c', name:'c', cmd:'x', shell:'CMD', sub:'', port:null, fav:false, folder:null}]}];"
       "render(); openItem('c')")
    assert js("""(() => {
        const asked = []; window.confirm = () => { asked.push(1); return true; };
        window.open = () => { asked.push(2); return null; };
        currentTab().io.term.options.linkHandler.activate(new MouseEvent('click'), 'http://example.com');
        return asked.length; })()""") == 0


def test_import_drops_requests_waiting_for_a_server(js):
    js("""window.cancelled = []; window.confirm = () => true;
        api.http.cancel = rid => cancelled.push(rid);
        api.store.importData = () => Promise.resolve('');
        state.data.projects = [{id:'p', name:'P', path:'C:/', base:'http://127.0.0.1:1', open:true, folders:[],
          commands:[], requests:[{id:'r', name:'R', method:'GET', url:'{{base}}/', headers:'', body:'', folder:null}]}];
        save(); openItem('r'); 0""")
    js("flushSave()")
    js("""{ const tab = tabOf('r'); startWaiting(tab); tab.waitingFor = 1; window.rid = tab.rid; }""")
    js("actions.importData()")
    assert js("[cancelled.includes(rid), tabOf('r').waitingFor ?? null, tabOf('r').state]") == [True, None, "idle"]


def test_import_drops_a_run_and_resend_still_restarting_the_server(js):
    js("""window.sent = []; window.confirm = () => true;
        api.http.waitPort = rid => sent.push(rid);
        api.store.importData = () => Promise.resolve('');
        window.release = null; restartCommand = () => new Promise(done => release = done);
        state.data.projects = [{id:'p', name:'P', path:'C:/', base:'http://127.0.0.1:1', open:true, folders:[],
          commands:[], requests:[{id:'r', name:'R', method:'GET', url:'{{base}}/', headers:'', body:'', folder:null}]}];
        save(); openItem('r'); 0""")
    js("flushSave()")
    js("window.resend = runAndResend(tabOf('r'), 'c', 1); 0")
    js("actions.importData()")
    js("release(); resend")
    assert js("sent") == []
