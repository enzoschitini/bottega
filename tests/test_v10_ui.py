"""The features of prototype V10: shortcuts, sidebar, project tools, error notebook and home."""

import json
import re
import socket
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from helpers import wait_until

UI = Path(__file__).resolve().parent.parent / "bottega" / "ui"

SEED = """state.data.settings.shell = 'CMD'; state.data.projects = [{id:'p', name:'Shop', path: PATH, base:'http://127.0.0.1:8000', open:true,
  folders:[],
  commands:[{id:'a', name:'First', cmd:'echo first', shell:'CMD', sub:'', port:null, fav:true, boot:true, folder:null},
            {id:'b', name:'Second', cmd:'echo second', shell:'CMD', sub:'', port:null, fav:false, folder:null}],
  requests:[{id:'r', name:'Users', method:'GET', url:'{{base}}/users', headers:'', body:'', folder:null}]}];
  render()"""

KEY = """(() => { const e = new KeyboardEvent('keydown', {key: KEYNAME, ctrlKey: true, repeat: REPEAT, bubbles: true, cancelable: true});
  document.body.dispatchEvent(e); return e.defaultPrevented; })()"""


def press(js, key, repeat=False):
    return js(KEY.replace("KEYNAME", json.dumps(key)).replace("REPEAT", "true" if repeat else "false"))


@pytest.fixture
def seeded(js, tmp_path):
    js("window.confirm = () => true")
    js(SEED.replace("PATH", json.dumps(str(tmp_path))))
    return js


def row(name):
    return f"[...document.querySelectorAll('#tree .row')].find(n => n.querySelector('.label span, .label')?.textContent === {name!r})"


def menu(js, name, entry):
    js(f"{row(name)}.querySelector('.i-more').click()")
    js(f"[...document.querySelectorAll('.menu button')].find(b => b.textContent === {entry!r}).click()")


def finished(js, tab):
    return wait_until(lambda: js(f"tabOf('{tab}')?.state") in ("done", "fail"), 30)


# --- pointer -------------------------------------------------------------------------------------


def test_the_pointer_is_never_replaced():
    for file in [*UI.glob("css/*.css"), UI / "index.html"]:
        for value in re.findall(r"cursor\s*:\s*([^;}\"']+)", file.read_text(encoding="utf-8")):
            # only the edges of the frameless window, as any Windows window does
            assert value.split()[0] in ("ns-resize", "ew-resize", "nwse-resize", "nesw-resize"), f"{file.name}: {value}"
    for file in UI.glob("js/*.js"):  # "cursor:" in terminal.js is the color of the text caret
        assert not re.search(r"style\.cursor|cursor\s*:\s*url", file.read_text(encoding="utf-8")), file.name


# --- shortcuts -----------------------------------------------------------------------------------


def test_ctrl_t_opens_a_terminal_and_ctrl_w_closes_the_tab(seeded):
    assert press(seeded, "t") is True
    assert seeded("tabs.map(t => t.kind)") == ["session"]
    assert press(seeded, "t", repeat=True) is True
    assert seeded("tabs.length") == 1
    seeded("openItem('a')")
    assert press(seeded, "w") is True
    assert seeded("tabs.map(t => t.kind)") == ["session"]
    press(seeded, "w")
    assert seeded("tabs.length") == 0
    assert press(seeded, "w") is True  # nothing to close, and the browser gets nothing


def test_tab_keys_do_nothing_behind_a_dialog(seeded):
    seeded("openItem('a'); openSettings()")
    assert [press(seeded, key) for key in "twr"] == [True, True, True]
    assert seeded("[tabs.length, tabs[0].state]") == [1, "idle"]


def test_ctrl_r_runs_the_command_of_the_tab_again(seeded):
    seeded("openItem('a')")
    assert press(seeded, "r") is True
    assert finished(seeded, "a")
    press(seeded, "r")
    assert wait_until(lambda: seeded("tabOf('a').state") == "done" and seeded("terminalText('a')").count("first") <= 2)


def test_ctrl_r_gives_a_session_a_new_shell(seeded):
    seeded("newSession()")
    assert wait_until(lambda: ">" in seeded("terminalText(active)"), 30)
    seeded("window.before = currentTab().io.sid")
    press(seeded, "r")
    assert wait_until(lambda: seeded("currentTab().io.sid && currentTab().io.sid !== before") is True, 30)
    assert seeded("tabs.length") == 1


# --- sidebar -------------------------------------------------------------------------------------


def test_one_list_per_project_with_menu_actions(seeded):
    assert seeded("[...document.querySelectorAll('#tree .item .label span')].map(n => n.textContent)") == [
        "First", "Second", "Users"]
    menu(seeded, "First", "Duplicate")
    assert seeded("state.data.projects[0].commands.map(c => c.name)") == ["First", "Second", "First (2)"]
    assert seeded("[...document.querySelectorAll('#tree .item .label span')].map(n => n.textContent)")[:2] == [
        "First", "First (2)"]
    menu(seeded, "First (2)", "Delete")
    assert seeded("state.data.projects[0].commands.length") == 2
    menu(seeded, "Second", "Add to favorites")
    assert seeded("state.data.projects[0].commands[1].fav") is True


DRAG = """(() => {
  const find = label => [...document.querySelectorAll('#tree .row')]
    .find(row => row.querySelector('.label span, .label')?.textContent === label);
  const source = find(SOURCE), target = find(TARGET), dataTransfer = new DataTransfer();
  const box = target.getBoundingClientRect(), clientY = box.top + box.height * AT;
  const fire = (node, type) => node.dispatchEvent(new DragEvent(type, {dataTransfer, clientY, bubbles: true, cancelable: true}));
  fire(source, 'dragstart'); fire(target, 'dragover'); fire(target, 'drop'); fire(source, 'dragend');
})()"""


def drag(js, source, target, at):
    js(DRAG.replace("SOURCE", json.dumps(source)).replace("TARGET", json.dumps(target)).replace("AT", str(at)))


def test_items_are_reordered_and_grouped_by_dragging(seeded):
    drag(seeded, "Users", "First", .1)
    assert seeded("[...document.querySelectorAll('#tree .item .label span')].map(n => n.textContent)") == [
        "Users", "First", "Second"]
    drag(seeded, "Users", "Second", .5)  # dropped in the middle: a folder with both
    assert seeded("state.data.projects[0].folders.length") == 1
    assert seeded("findItem('r').item.folder === findItem('b').item.folder") is True
    assert seeded("findItem('a').item.folder") is None


def test_deleting_a_folder_deletes_what_is_in_it(seeded):
    drag(seeded, "First", "Second", .5)
    seeded("renaming = null; render()")
    menu(seeded, "New folder", "Delete folder and contents")
    assert seeded("[state.data.projects[0].folders.length, state.data.projects[0].commands.length]") == [0, 0]


def test_new_item_dialog_creates_a_request(seeded):
    seeded("""editCommand(null, 'p'); const f = $('cmdForm'); f.elements.kind.value = 'request';
        f.elements.kind[1].dispatchEvent(new Event('change', {bubbles: true}));
        f.elements.name.value = 'Health'; f.elements.url.value = '{{base}}/health'; f.requestSubmit()""")
    assert seeded("state.data.projects[0].requests.map(r => r.name)") == ["Users", "Health"]
    assert seeded("currentTab().kind") == "request"


def test_command_form_keeps_start_with_project(seeded):
    seeded("editCommand('b'); $('cmdForm').elements.boot.checked = true; $('cmdForm').requestSubmit()")
    assert seeded("findItem('b').item.boot") is True


# --- project tools -------------------------------------------------------------------------------


def test_start_project_lists_first_and_runs_only_after_the_click(seeded):
    seeded("startProject(state.data.projects[0])")
    assert seeded("$('toolDialog').open") is True
    assert seeded("$('toolDialog').textContent").count("echo first") == 1
    assert "echo second" not in seeded("$('toolDialog').textContent")
    assert seeded("tabs.length") == 0
    seeded("$('toolDialog').querySelector('.primary').click()")
    assert finished(seeded, "a")
    assert seeded("tabs.map(t => t.id)") == ["a"]


def test_a_taken_port_is_reported_instead_of_running(seeded):
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        port = server.getsockname()[1]
        seeded(f"findItem('a').item.port = {port}; runCommand('a')")
        assert finished(seeded, "a")
        assert seeded("tabOf('a').state") == "fail"
        text = seeded("currentTab().element.querySelector('.bar').textContent")
        assert str(port) in text and "python" in text.lower()
        assert "End it and start" not in text  # not ours to end
        seeded("[...currentTab().element.querySelectorAll('.bar button')].find(b => b.textContent === 'Run anyway').click()")
        assert wait_until(lambda: seeded("tabOf('a').state") == "done", 30)


def test_detected_commands_are_saved_only_when_ticked(seeded, tmp_path):
    (tmp_path / "package.json").write_text(json.dumps({"scripts": {"build": "x", "dev": "y"}}), encoding="utf-8")
    seeded("detectCommands(state.data.projects[0])")
    assert wait_until(lambda: seeded("$('toolDialog').querySelectorAll('input').length") == 2)
    seeded("$('toolDialog').querySelectorAll('input')[1].checked = true; $('toolDialog').querySelector('.primary').click()")
    assert seeded("state.data.projects[0].commands.map(c => c.cmd)") == ["echo first", "echo second", "npm run dev"]
    assert seeded("tabs.length") == 0


def test_repository_file_leaves_secrets_out_and_imports_without_running(seeded, tmp_path):
    seeded("""findItem('r').item.headers = 'Authorization: Bearer abc123\\nX-Api-Key: k9\\nAccept: text/plain';
        findItem('b').item.cmd = 'set TOKEN=zzz111'; showRepo(state.data.projects[0])""")
    text = seeded("$('toolDialog').querySelector('textarea').value")
    assert "abc123" not in text and "k9" not in text and "zzz111" not in text and "Accept: text/plain" in text
    seeded("$('toolDialog').querySelector('.primary').click()")
    assert wait_until(lambda: (tmp_path / "bottega.json").exists())
    (tmp_path / "bottega.json").write_text(json.dumps({"commands": [{"name": "Seed", "command": "echo seed"}]}),
                                          encoding="utf-8")
    seeded("showImport(state.data.projects[0])")
    assert wait_until(lambda: "echo seed" in seeded("$('toolDialog').textContent"))
    seeded("$('toolDialog').querySelector('.primary').click()")
    assert seeded("state.data.projects[0].commands.at(-1).name") == "Seed"
    assert seeded("tabs.length") == 0


# --- error notebook and metrics ------------------------------------------------------------------


def test_a_failure_is_recorded_without_its_secrets(seeded):
    seeded("findItem('a').item.cmd = 'echo password=hunter2 & exit 3'; runCommand('a')")
    assert finished(seeded, "a")
    assert wait_until(lambda: seeded("state.data.projects[0].errors?.length") == 1)
    error = seeded("state.data.projects[0].errors[0]")
    assert error["count"] == 1 and "hunter2" not in json.dumps(error) and "•••" in error["report"]
    assert seeded("$('notes').querySelector('b').textContent") == "1"
    seeded("restartCommand('a')")
    assert wait_until(lambda: seeded("state.data.projects[0].errors[0].count") == 2, 30)
    seeded("showNotebook()")
    assert "First" in seeded("$('toolDialog').textContent")


@pytest.mark.parametrize("text, secret", [
    ("Authorization: Bearer abc.def", "abc.def"),
    ('{"access_token": "q1w2e3"}', "q1w2e3"),
    ("AWS_SECRET_ACCESS_KEY=wJalrXUt", "wJalrXUt"),
    ("Cookie: sid=9f8e7d; theme=dark", "9f8e7d"),
    ("postgresql://app:hunter2@localhost/db", "hunter2"),
    ("tool --password s3cret", "s3cret"),
    ("key ghp_abcdefghijklmnopqrstuvwxyz012345", "ghp_abcdefghijklmnopqrstuvwxyz012345"),
])
def test_redaction(js, text, secret):
    assert secret not in js(f"redact({json.dumps(text)}).text")


def test_redaction_keeps_ordinary_output(js):
    text = "def test_token_expired(client):\n1 failed, 27 passed"
    assert js(f"redact({json.dumps(text)})") == {"text": text, "n": 0}


def test_home_shows_processes_and_metrics(seeded):
    assert seeded("$('home').querySelectorAll('.pet').length") == 1
    seeded("$('home').querySelector('.card-toggle').click()")
    assert seeded("$('home').querySelectorAll('tbody tr').length") == 2
    seeded("$('home').querySelector('tbody tr button.run').click()")
    assert seeded("active") is None  # ran without leaving the home screen
    assert finished(seeded, "a")
    seeded("[...$('home').querySelectorAll('.switch button')].find(b => b.textContent === 'Metrics').click()")
    assert seeded("[...$('home').querySelectorAll('.tiles strong')].map(n => n.textContent)")[:3] == ["0", "1", "0"]
    seeded("resetMetrics()")
    assert seeded("[...$('home').querySelectorAll('.tiles strong')].map(n => n.textContent)")[:3] == ["0", "0", "0"]


# --- tabs ----------------------------------------------------------------------------------------


def test_tabs_group_by_project_and_close_all(seeded):
    seeded("openItem('a'); openItem('r'); go(null); newSession(); openItem('r'); actions.groupTabs()")
    assert seeded("[...$('tabs').querySelectorAll('.group-chip')].map(n => n.firstChild.textContent)") == [
        "Shop", "Terminals"]
    seeded("$('tabs').querySelector('.group-chip').click()")
    assert seeded("$('tabs').querySelectorAll('.tab').length") == 1
    seeded("openItem('a')")  # going to a tab opens its group
    assert seeded("$('tabs').querySelectorAll('.tab').length") == 3
    seeded("$('tabs').querySelector('.close-all').click()")
    assert seeded("tabs.length") == 0


def test_real_key_presses_reach_the_tabs_and_never_reload_the_page(page, js):
    """The same keys, typed through Qt: the browser engine must not act on them itself."""
    page.show()
    page.setFocus()
    js("window.mark = 1; document.body.focus()")
    target = page.focusProxy()

    def key(k):
        QTest.keyClick(target, k, Qt.KeyboardModifier.ControlModifier)

    key(Qt.Key.Key_T)
    assert wait_until(lambda: js("tabs.length") == 1)
    key(Qt.Key.Key_R)
    key(Qt.Key.Key_W)
    assert wait_until(lambda: js("tabs.length") == 0)
    assert js("window.mark") == 1
