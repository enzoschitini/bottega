"""Command and session tabs with real shells (CMD only: see test_terminal.py)."""

import json
import sys
import time

import pytest
from PySide6.QtCore import QThread

from bottega.bridges.terminal import TerminalBridge

from helpers import free_port, port_open, wait_until


@pytest.fixture
def project(js, tmp_path):
    """Adds a project in a temporary folder with the given CMD commands, ids c, d, ..."""

    def _project(*commands, path=None):
        data = {
            "id": "p", "name": "Proj", "path": str(path or tmp_path), "base": "", "open": True,
            "folders": [], "requests": [],
            "commands": [
                {"id": "cdef"[i], "name": f"cmd{i}", "cmd": command, "shell": "CMD", "sub": "",
                 "port": None, "fav": False, "folder": None}
                for i, command in enumerate(commands)
            ],
        }
        js(f"state.data.projects = [{json.dumps(data)}]; state.data.settings.shell = 'CMD'; render()")

    return _project


@pytest.fixture
def manager(page):
    return page.bridges["terminal"].manager


def press_enter(js, text=None):
    """An Enter typed by someone who has seen the prompt (see the guard after a command ends)."""
    js("currentTab().io.refocused = -Infinity")
    if text is not None:
        js(f"currentTab().element.querySelector('input').value = {json.dumps(text)};"
           "currentTab().element.querySelector('input').dispatchEvent(new Event('input'))")
    js("currentTab().element.querySelector('input').dispatchEvent("
       "new KeyboardEvent('keydown', {key:'Enter', bubbles:true, cancelable:true}))")


def wait_text(js, text, tab="c", timeout=20):
    assert wait_until(lambda: text in js(f"terminalText('{tab}')"), timeout), js(f"terminalText('{tab}')")


def wait_state(js, state, timeout=20):
    assert wait_until(lambda: js("currentTab().state") == state, timeout), js("terminalText(active)")


def test_enter_runs_and_shows_output(js, project):
    project("echo ola")
    js("openItem('c')")
    assert js("currentTab().element.querySelector('input').value") == "echo ola"
    press_enter(js)
    wait_text(js, "process exited with code 0")
    wait_state(js, "done")
    text = js("terminalText('c')")
    assert "echo ola" in text and "\nola" in text
    assert js("currentTab().element.querySelector('.prompt').hidden") is False


def test_edited_prompt_runs_once_without_changing_the_saved_command(js, project):
    project("echo saved")
    js("openItem('c')")
    press_enter(js, "set /a 6*7")
    wait_text(js, "42")
    wait_state(js, "done")
    assert js("findItem('c').item.cmd") == "echo saved"


def test_exit_code_marks_the_tab_as_failed(js, project):
    project("exit 3")
    js("runCommand('c')")
    wait_state(js, "fail")
    wait_text(js, "process exited with code 3")


def test_missing_folder_is_reported(js, project, tmp_path):
    project("echo never", path=tmp_path / "nope")
    js("runCommand('c')")
    wait_state(js, "fail")
    wait_text(js, "Project folder not found.")


def test_runs_keep_history_and_restart_clears_it(js, project):
    project("echo first-run")
    js("runCommand('c')")
    wait_state(js, "done")
    press_enter(js, "echo second-run")
    wait_text(js, "second-run")
    wait_state(js, "done")
    wait_text(js, "first-run")
    js("restartCommand('c')")
    assert wait_until(lambda: "second-run" not in js("terminalText('c')"), 10)
    wait_text(js, "first-run")
    wait_state(js, "done")


def test_the_screen_of_a_run_starts_at_the_top(js, project):
    """The pseudo console addresses rows from 1: the xterm view must start where it does."""
    project("echo one")
    js("runCommand('c')")
    wait_state(js, "done")
    press_enter(js, "echo two")
    wait_text(js, "two")
    wait_state(js, "done")
    top = js("(b => b.getLine(b.baseY).translateToString(true))(currentTab().io.term.buffer.active)")
    assert top == "two"


def test_stop_ends_the_process(js, project, manager):
    port = free_port()
    project(f'"{sys.executable}" -m http.server {port} --bind 127.0.0.1')
    js("runCommand('c')")
    assert wait_until(lambda: port_open(port), 20)
    assert js("[currentTab().state, currentTab().element.querySelector('.prompt').hidden]") == ["run", True]
    js("actions.stop()")
    assert wait_until(lambda: not port_open(port), 10)
    wait_state(js, "done")
    wait_text(js, "process interrupted")
    assert manager.running_count() == 0


def test_closing_the_tab_ends_the_process(js, project, manager):
    port = free_port()
    project(f'"{sys.executable}" -m http.server {port} --bind 127.0.0.1')
    js("runCommand('c')")
    assert wait_until(lambda: port_open(port), 20)
    js("closeTab('c')")
    assert wait_until(lambda: not port_open(port), 10)
    assert manager.running_count() == 0


def test_free_session_is_an_interactive_shell(js, project, manager):
    project()
    js("newSession()")
    wait_text(js, ">", tab="s1")
    assert js("currentTab().element.querySelector('input')") is None
    js("currentTab().io.term.input('set /a 6*7\\r')")
    wait_text(js, "42", tab="s1")
    assert manager.running_count() == 0
    js("currentTab().io.term.input('exit\\r')")
    wait_text(js, "process exited", tab="s1")
    wait_state(js, "done")


def test_ctrl_c_copies_a_selection_and_otherwise_reaches_the_process(js, project):
    project("ping -t 127.0.0.1")
    js("runCommand('c')")
    wait_text(js, "TTL")
    ctrl_c = """(() => { const io = currentTab().io; window.sent = [];
        const listener = io.term.onData(d => sent.push(d));
        io.term.textarea.dispatchEvent(new KeyboardEvent('keydown',
          {key:'c', code:'KeyC', keyCode:67, ctrlKey:true, bubbles:true, cancelable:true}));
        listener.dispose(); return sent; })()"""
    js("currentTab().io.term.selectAll()")
    assert js(ctrl_c) == []
    assert js("currentTab().state") == "run"
    js("currentTab().io.term.clearSelection()")
    assert js(ctrl_c) == ["\x03"]
    assert wait_until(lambda: js("currentTab().state") != "run", 10)


def test_theme_and_font_size_reach_open_terminals(js, project):
    project("echo ola")
    js("openItem('c'); window.term = currentTab().io.term; 0")
    assert js("[term.options.fontSize, term.options.theme.background]") == [13, "#17171a"]
    js("state.data.settings.theme = 'light'; state.data.settings.size = '17'; applySettings()")
    assert js("[term.options.fontSize, term.options.theme.background]") == [17, "#ffffff"]


def test_terminal_fits_the_view_and_tells_the_process(js, project, page):
    project()
    js("newSession()")
    wait_text(js, ">", tab="s1")
    before = js("currentTab().io.term.cols")
    assert before > 40
    page.resize(900, 600)
    assert wait_until(lambda: js("currentTab().io.term.cols") < before, 10)
    cols = js("currentTab().io.term.cols")
    js("currentTab().io.term.input('mode con\\r')")
    assert wait_until(lambda: str(cols) in js("terminalText('s1')"), 10), js("terminalText('s1')")


def test_flood_keeps_ui_responsive(js, project):
    project("for /l %i in (1,1,100000) do @echo line%i")
    js("runCommand('c')")
    slowest = 0.0
    deadline = time.monotonic() + 90
    while js("tabs[0].state", timeout=30) == "run":
        assert time.monotonic() < deadline
        start = time.monotonic()
        js("1", timeout=30)
        slowest = max(slowest, time.monotonic() - start)
        wait_until(lambda: False, 0.1)
    assert js("tabs[0].state") == "done"
    assert slowest < 1.0
    wait_text(js, "line100000", timeout=30)


def test_output_is_delivered_in_batches(qtbot):
    bridge = TerminalBridge()
    received = []
    bridge.output.connect(lambda sid, data: received.append((sid, data)))
    bridge.exited.connect(lambda sid, code: received.append((sid, code)))

    class Reader(QThread):
        def run(self):
            for i in range(500):
                bridge.push_output("a", f"{i};")
            bridge.push_output("b", "x")
            bridge.push_exit("a", 2)

    reader = Reader()
    reader.start()
    assert wait_until(lambda: ("a", 2) in received, 5)
    reader.wait()
    text = "".join(data for sid, data in received if sid == "a" and isinstance(data, str))
    assert text == "".join(f"{i};" for i in range(500))  # in order, and before the exit
    assert received[-1] == ("a", 2)
    assert len(received) < 50


ENTER = "new KeyboardEvent('keydown', {key:'Enter', code:'Enter', keyCode:13, bubbles:true, cancelable:true, repeat:%s})"


def test_a_held_enter_does_not_run(js, project):
    project("echo ola")
    js("openItem('c')")
    js(f"currentTab().element.querySelector('input').dispatchEvent({ENTER % 'true'}); 0")
    assert js("currentTab().state") == "idle"


def test_enter_just_after_the_command_ended_does_not_run_it_again(js, project):
    """The user was answering the program; the focus jumped to the prompt under their finger."""
    project("echo ola")
    js("openItem('c')")
    state = js(f"""(() => {{ const tab = currentTab(); tab.io.used = true; tab.state = 'run'; render();
        tab.io.term.focus(); finished(tab, 0);
        tab.element.querySelector('input').dispatchEvent({ENTER % 'false'}); return tab.state; }})()""")
    assert state == "done"
    wait_until(lambda: False, 0.7)  # past the guard: a real Enter runs again
    js(f"currentTab().element.querySelector('input').dispatchEvent({ENTER % 'false'}); 0")
    wait_text(js, "process exited with code 0")


def test_a_held_enter_does_not_reach_the_process(js, project):
    project("ping -n 30 127.0.0.1")
    js("runCommand('c')")
    wait_text(js, "TTL")
    send = """(repeat => {{ const term = currentTab().io.term, sent = [];
        const listener = term.onData(d => sent.push(d));
        term.textarea.dispatchEvent({event});
        listener.dispose(); return sent; }})({value})"""
    assert js(send.format(event=ENTER % "repeat", value="true")) == []
    assert js(send.format(event=ENTER % "repeat", value="false")) == ["\r"]


def test_bridge_returns_the_error_code(js, tmp_path):
    missing = json.dumps(str(tmp_path / "nope"))
    assert js(f"api.terminal.start('x', 'CMD', {missing}, 'dir', 80, 24)") == "cwd_missing"
