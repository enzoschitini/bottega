import json

import pytest

from bottega import dialogs as windows_dialogs

from helpers import wait_until


@pytest.fixture(autouse=True)
def dialogs(monkeypatch):
    """No test opens a real dialog: each one answers with what is in this dict."""
    answers = {"save": "", "open": "", "folder": ""}
    monkeypatch.setattr(windows_dialogs, "save_file", lambda *a: answers["save"])
    monkeypatch.setattr(windows_dialogs, "open_file", lambda *a: answers["open"])
    monkeypatch.setattr(windows_dialogs, "pick_folder", lambda *a: answers["folder"])
    return answers


def add_project(js, name="P"):
    js(f"actions.project(); $('projForm').elements.name.value = '{name}';"
       "$('projForm').elements.path.value = 'C:/x'; $('projForm').requestSubmit()")


def add_command(js, name):
    js(f"actions.command(); $('cmdForm').elements.name.value = '{name}';"
       f"$('cmdForm').elements.cmd.value = 'echo {name}'; $('cmdForm').requestSubmit()")


DRAG = """(() => {
  const find = label => [...document.querySelectorAll('#tree .row')]
    .find(row => row.querySelector('.label span, .label')?.textContent === label);
  const source = find(SOURCE), target = find(TARGET), dataTransfer = new DataTransfer();
  const box = target.getBoundingClientRect(), clientY = box.top + box.height / 2;
  const fire = (node, type) => node.dispatchEvent(new DragEvent(type, {dataTransfer, clientY, bubbles: true, cancelable: true}));
  fire(source, 'dragstart'); fire(target, 'dragover'); fire(target, 'drop'); fire(source, 'dragend');
})()"""


def drag(js, source, target):
    js(DRAG.replace("SOURCE", json.dumps(source)).replace("TARGET", json.dumps(target)))


@pytest.fixture
def two_commands(js):
    js("window.confirm = () => true")
    add_project(js)
    add_command(js, "one")
    add_command(js, "two")
    return js


NEW_FOLDER = """document.querySelector('#tree .row.project .i-more').click();
    [...document.querySelectorAll('.menu button')].find(b => b.textContent === 'New folder').click()"""


def stored(data_dir):
    return json.loads((data_dir / "data.json").read_text(encoding="utf-8"))


def test_project_command_and_folder_persist(two_commands, reload, data_dir):
    js = two_commands
    js(NEW_FOLDER)
    js("""const input = document.querySelector('#tree input'); input.value = 'Servers';
          input.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true}))""")
    reload()
    assert js("state.data.projects[0].name") == "P"
    assert js("state.data.projects[0].commands.map(c => c.name)") == ["one", "two"]
    assert js("state.data.projects[0].folders.map(f => f.name)") == ["Servers"]
    assert stored(data_dir)["projects"][0]["folders"][0]["name"] == "Servers"


def test_dragging_a_command_onto_another_creates_a_folder(two_commands, reload):
    js = two_commands
    drag(js, "one", "two")
    assert js("state.data.projects[0].folders.length") == 1
    folder = js("state.data.projects[0].folders[0].id")
    assert js("state.data.projects[0].commands.map(c => c.folder)") == [folder, folder]
    reload()
    assert js("state.data.projects[0].commands.map(c => c.folder)") == [folder, folder]
    drag(js, "one", "P")
    assert js("state.data.projects[0].commands.map(c => c.folder)") == [None, folder]


def test_folder_delete_removes_its_items_after_asking(two_commands, reload):
    js = two_commands
    drag(js, "one", "two")
    js("renaming = null; render(); window.confirm = () => false")
    delete = """document.querySelector('#tree .row.group .i-more').click();
        document.querySelector('.menu button.danger').click()"""
    js(delete)
    assert js("state.data.projects[0].commands.length") == 2
    js("window.confirm = () => true")
    js(delete)
    reload()
    assert js("[state.data.projects[0].folders, state.data.projects[0].commands]") == [[], []]


def test_removing_a_project_closes_its_tabs(two_commands):
    js = two_commands
    add_project(js, "Other")
    js("openItem(state.data.projects[0].commands[0].id)")
    js("editProject(state.data.projects[0].id); actions.removeProject()")
    assert js("tabs.length") == 0
    assert js("state.data.projects.map(p => p.name)") == ["Other"]


def test_token_survives_reload_but_is_not_in_the_file(js, reload, data_dir):
    add_project(js)
    js("""state.data.projects[0].requests.push({id: 'r', name: 'R', method: 'GET', url: 'x',
          headers: 'Authorization: Bearer abc123', body: '', folder: null}); save()""")
    reload()
    assert js("state.data.projects[0].requests[0].headers") == "Authorization: Bearer abc123"
    assert "abc123" not in (data_dir / "data.json").read_text(encoding="utf-8")


def test_save_error_is_reported(js):
    assert js("api.store.save({version: 1})") == "save_failed"


def test_recovered_data_is_announced(js, reload, data_dir):
    add_project(js, "one")
    js("flushSave()")
    add_project(js, "two")
    js("flushSave()")
    (data_dir / "data.json").write_text("{half", encoding="utf-8")
    reload()
    assert js("$('notice').textContent") == "The data file was damaged. A backup was restored."


def test_folder_picker_fills_the_field(js, dialogs, tmp_path):
    dialogs["folder"] = tmp_path.as_posix()
    js("actions.project(); actions.pickFolder()")
    assert wait_until(lambda: js("$('projForm').elements.path.value") == str(tmp_path))
    dialogs["folder"] = ""
    assert js("api.store.pickFolder('')") == ""


def test_export_then_import(two_commands, dialogs, tmp_path, data_dir):
    js = two_commands
    assert js("api.store.exportData()") == "cancelled"
    exported = tmp_path / "export.json"
    dialogs["save"] = str(exported)
    js("actions.exportData()")
    assert [c["name"] for c in json.loads(exported.read_text(encoding="utf-8"))["projects"][0]["commands"]] == [
        "one", "two"]

    js("state.data.projects = []; save()")
    dialogs["open"] = str(exported)
    js("actions.importData()")
    assert js("state.data.projects[0].commands.map(c => c.name)") == ["one", "two"]
    assert js("[tabs.length, runningCommands()]") == [0, 0]  # importing runs nothing
    js("flushSave()")
    assert len(stored(data_dir)["projects"]) == 1
    assert json.loads((data_dir / "data.json.before-import").read_text(encoding="utf-8"))["projects"] == []


def test_import_needs_confirmation_and_a_valid_file(two_commands, dialogs, tmp_path):
    js = two_commands
    bad = tmp_path / "bad.json"
    bad.write_text("nope")
    dialogs["open"] = str(bad)
    assert js("api.store.importData()") == "import_invalid"
    js("actions.importData()")
    assert js("$('notice').textContent") == "This file is not a valid Bottega export."
    js("window.confirm = () => false; window.called = false;"
       "api.store.importData = () => { called = true; return Promise.resolve(''); }")
    js("actions.importData()")
    assert js("[called, state.data.projects[0].commands.length]") == [False, 2]


def test_import_warns_when_commands_are_running(two_commands):
    js = two_commands
    js("window.asked = []; window.confirm = text => { asked.push(text); return false; }")
    js("actions.importData()")
    js("openItem(state.data.projects[0].commands[0].id); tabs[0].state = 'run'; actions.importData()")
    idle, running = js("asked")
    assert idle == "Replace all current data?"
    assert running == "Replace all current data? Importing may stop the commands that are running."
