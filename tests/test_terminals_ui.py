"""Terminals of a project and generic ones, saved terminal items, descriptions and the sidebar header."""

import json

import pytest

from helpers import wait_until


@pytest.fixture
def seeded(js, tmp_path):
    (tmp_path / "api").mkdir()
    data = [{
        "id": "p", "name": "Shop", "path": str(tmp_path), "base": "", "open": True, "requests": [
            {"id": "r", "name": "Users", "method": "GET", "url": "{{base}}/users", "headers": "", "body": "",
             "folder": None, "desc": "lists everyone"}],
        "folders": [{"id": "f", "name": "Tools", "open": True}],
        "commands": [
            {"id": "a", "name": "First", "cmd": "echo first", "shell": "CMD", "sub": "", "port": None,
             "fav": False, "boot": True, "folder": None, "desc": "says first"},
            {"id": "x", "name": "Shell", "cmd": "", "terminal": True, "shell": "CMD", "sub": "api", "port": None,
             "fav": False, "boot": False, "folder": "f"},
        ],
    }]
    js("window.confirm = () => true")
    js(f"state.data.settings.shell = 'CMD'; state.data.projects = {json.dumps(data)}; render()")
    return js


@pytest.fixture
def manager(page):
    return page.bridges["terminal"].manager


def wait_text(js, text, tab, timeout=20):
    assert wait_until(lambda: text in js(f"terminalText('{tab}')"), timeout), js(f"terminalText('{tab}')")


def tree(js, selector):
    return js(f"[...document.querySelectorAll('#tree {selector}')].map(n => n.textContent)")


def submit(js, kind, fields, item="null"):
    js(f"""editCommand({item}, 'p'); const f = $('cmdForm');
        const radio = [...f.elements.kind].find(r => r.value === '{kind}'); radio.checked = true;
        radio.dispatchEvent(new Event('change', {{bubbles: true}}));
        for (const [name, value] of Object.entries({json.dumps(fields)})) f.elements[name].value = value;
        f.requestSubmit()""")


# --- Ctrl+T --------------------------------------------------------------------------------------


@pytest.mark.parametrize("tab", ["a", "r", "x"])
def test_new_terminal_from_a_project_tab_is_in_its_folder(seeded, tmp_path, tab):
    seeded(f"openItem('{tab}'); newSession()")
    assert seeded("[currentTab().kind, currentTab().project, currentTab().cwd]") == ["session", "p", str(tmp_path)]
    seeded("newSession()")  # from a terminal of the project: the same project again
    assert seeded("currentTab().project") == "p"


def test_new_terminal_from_home_or_a_generic_one_is_generic(seeded):
    seeded("newSession()")
    assert seeded("[currentTab().project, currentTab().cwd]") == [None, "C:\\"]
    seeded("newSession()")
    assert seeded("[currentTab().project, currentTab().cwd]") == [None, "C:\\"]


def test_project_terminals_are_shown_with_their_project(seeded):
    seeded("newSession(); openItem('a'); newSession()")
    assert tree(seeded, ".block:first-child .item.session .label span") == ["Session 2"]
    assert tree(seeded, ".block:last-child .item.session .label span") == ["Session 1"]
    assert seeded("[...$('tabs').querySelectorAll('.name')].map(n => n.textContent)") == [
        "Session 1", "First", "Session 2 · Shop"]
    seeded("actions.groupTabs()")
    assert seeded("[...$('tabs').querySelectorAll('.group-chip')].map(n => n.firstChild.textContent)") == [
        "Terminals", "Shop"]
    assert seeded("$('tabs').querySelectorAll('.set')[1].querySelectorAll('.tab').length") == 2


def test_a_collapsed_project_opens_to_show_its_new_terminal(seeded):
    seeded("openItem('a'); state.data.projects[0].open = false; render(); newSession()")
    assert seeded("state.data.projects[0].open") is True


def test_removing_the_project_keeps_its_terminal_as_a_generic_one(seeded, manager):
    seeded("openItem('a'); newSession()")
    wait_text(seeded, ">", "s1")
    seeded("editProject('p'); actions.removeProject()")
    assert seeded("tabs.map(t => t.id)") == ["s1"]
    assert tree(seeded, ".item.session .label span") == ["Session 1"]
    seeded("actions.groupTabs()")
    assert seeded("$('tabs').querySelector('.group-chip').firstChild.textContent") == "Terminals"
    seeded("currentTab().io.term.input('set /a 6*7\\r')")
    wait_text(seeded, "42", "s1")


# --- terminal items ------------------------------------------------------------------------------


def test_dialog_creates_a_terminal(seeded):
    assert seeded("[...$('cmdForm').elements.kind].map(r => r.value)") == ["command", "request", "terminal"]
    submit(seeded, "terminal", {"name": "Python", "sub": "api/", "desc": "  a REPL  "})
    item = seeded("state.data.projects[0].commands.at(-1)")
    assert {key: item[key] for key in ("name", "cmd", "terminal", "shell", "sub", "desc", "boot", "port")} == {
        "name": "Python", "cmd": "", "terminal": True, "shell": "CMD", "sub": "api", "desc": "a REPL",
        "boot": False, "port": None}
    assert seeded("tabs.length") == 0
    seeded(f"editCommand('{item['id']}')")
    assert seeded("""[$('cmdForm').elements.kind.value, $('delBtn').hidden,
        ['cmd', 'port', 'boot', 'url', 'method'].every(n => $('cmdForm').elements[n].closest('label').hidden),
        ['sub', 'shell', 'desc', 'fav'].some(n => $('cmdForm').elements[n].closest('label').hidden)]""") == [
        "terminal", False, True, False]
    seeded("actions.delete()")
    assert seeded("state.data.projects[0].commands.map(c => c.name)") == ["First", "Shell"]


def test_dialog_fields_come_back_after_choosing_terminal(seeded):
    seeded("""editCommand(null, 'p'); const f = $('cmdForm');
        for (const value of ['terminal', 'command']) {
          const radio = [...f.elements.kind].find(r => r.value === value); radio.checked = true;
          radio.dispatchEvent(new Event('change', {bubbles: true}));
        }""")
    assert seeded("['cmd', 'port', 'boot'].some(n => $('cmdForm').elements[n].disabled)") is False


def test_opening_a_terminal_item_gives_a_shell_in_its_folder(seeded, manager, tmp_path):
    seeded("findItem('x').item.cmd = 'echo never-run'; openItem('x')")
    assert seeded("currentTab().kind") == "terminal"
    wait_text(seeded, str(tmp_path / "api") + ">", "x")
    assert seeded("currentTab().element.querySelector('input')") is None
    assert seeded("[$('cmdline').textContent, runningCommands(), $('statusL').textContent]") == [
        "Shop " + str(tmp_path / "api"), 0, "Ready, CMD"]
    assert "never-run" not in seeded("terminalText('x')")
    assert manager.running_count() == 0


def test_restart_and_play_give_a_terminal_item_a_new_shell(seeded):
    seeded("runCommand('x')")
    wait_text(seeded, ">", "x")
    for again in ("refreshTab()", "restartCommand('x')"):
        seeded(f"window.before = currentTab().io.sid; {again}")
        assert wait_until(lambda: seeded("!!currentTab().io.sid && currentTab().io.sid !== before"), 30), again
    seeded("currentTab().io.term.input('exit\\r')")
    assert wait_until(lambda: seeded("currentTab().state") == "done", 30)
    seeded("runCommand('x')")
    assert wait_until(lambda: seeded("currentTab().state === 'idle' && !!currentTab().io.sid"), 30)
    assert seeded("tabs.length") == 1


def test_a_terminal_item_is_not_counted_or_started_as_a_command(seeded):
    seeded("findItem('x').item.boot = true; startProject(state.data.projects[0])")
    assert seeded("$('toolDialog').querySelectorAll('.list-item').length") == 1
    seeded("$('toolDialog').close(); runInBackground('x')")
    assert seeded("tabs.length") == 0
    assert seeded("$('tree').querySelector('.project .count').textContent") == "0/1"
    seeded("$('home').querySelector('.card-toggle').click()")
    assert seeded("[...$('home').querySelectorAll('tbody tr .name')].map(n => n.textContent)") == ["First"]
    seeded("openItem('x'); tabOf('x').state = 'fail'; go(null)")
    assert seeded("$('home').querySelector('.pet.worry')") is None


def test_a_terminal_item_in_the_sidebar(seeded):
    row = "[...document.querySelectorAll('#tree .item.terminal')][0]"
    assert seeded(f"[!!{row}.querySelector('.lead svg'), !!{row}.querySelector('.i-stop')]") == [True, False]
    seeded(f"{row}.querySelector('.i-more').click()")
    seeded("[...document.querySelectorAll('.menu button')].find(b => b.textContent === 'Duplicate').click()")
    assert seeded("state.data.projects[0].commands.map(c => [c.name, !!c.terminal])")[-1] == ["Shell (2)", True]
    seeded(f"{row}.querySelector('.i-terminal').click()")
    assert seeded("[active, currentTab().kind]") == ["x", "terminal"]
    seeded("findItem('x').project.commands.splice(1, 1); save()")
    assert seeded("tabs.length") == 0


# --- description ---------------------------------------------------------------------------------


def test_description_is_saved_shown_and_cleared(seeded):
    assert tree(seeded, ".item small.desc") == ["says first", "lists everyone"]
    assert seeded("$('tree').querySelector('.item.cmd .label').title") == "says first\necho first"
    submit(seeded, "command", {"desc": "greets"}, item="'a'")
    assert seeded("findItem('a').item.desc") == "greets"
    seeded("editCommand('r')")
    assert seeded("$('cmdForm').elements.desc.value") == "lists everyone"
    submit(seeded, "request", {"desc": " "}, item="'r'")
    assert seeded("'desc' in findItem('r').item") is False


def test_description_is_text_only(seeded):
    seeded("findItem('a').item.desc = '<img src=x onerror=1>'; render()")
    assert seeded("$('tree').querySelector('img')") is None


def test_repository_file_carries_terminals_and_descriptions(seeded):
    seeded("findItem('a').item.desc = 'password=hunter2'; showRepo(state.data.projects[0])")
    repo = json.loads(seeded("$('toolDialog').querySelector('textarea').value"))
    assert repo["commands"][1] == {"name": "Shell", "terminal": True, "shell": "CMD", "sub": "api"}
    assert "hunter2" not in repo["commands"][0]["description"]
    assert repo["requests"][0]["description"] == "lists everyone"


def test_repository_import_of_terminals(seeded):
    found = {"requests": [], "commands": [
        {"name": "Shell", "cmd": "", "terminal": True, "shell": "CMD", "sub": "api", "port": None, "boot": False},
        {"name": "Root", "cmd": "", "terminal": True, "shell": "CMD", "sub": "", "port": None, "boot": False,
         "desc": "at the top"}]}
    seeded(f"api.project.readRepo = () => Promise.resolve({json.dumps(found)}); showImport(state.data.projects[0])")
    assert wait_until(lambda: seeded("$('toolDialog').open"))
    assert seeded("$('toolDialog').querySelectorAll('.list-item').length") == 1
    seeded("$('toolDialog').querySelector('.primary').click()")
    item = seeded("state.data.projects[0].commands.at(-1)")
    assert (item["name"], item["terminal"], item["desc"]) == ("Root", True, "at the top")
    assert seeded("tabs.length") == 0


# --- sidebar header ------------------------------------------------------------------------------


def test_header_counts_and_collapses_everything(seeded):
    assert seeded("$('sideHead').querySelector('span').textContent") == "1 project · 3 items"
    seeded("newSession()")
    seeded("$('sideHead').querySelector('button').click()")
    assert seeded("state.data.projects.map(p => [p.open, p.folders.map(f => f.open)])") == [[False, [False]]]
    assert seeded("$('tree').querySelectorAll('.item').length") == 0
    seeded("state.data.projects = []; save()")
    assert seeded("$('sideHead').hidden") is True


def test_the_header_button_turns_into_expand(seeded):
    click = "$('sideHead').querySelector('button').click()"
    title = "$('sideHead').querySelector('button').title"
    assert seeded(title) == "Collapse all"
    seeded(click)
    assert seeded(title) == "Expand all"
    seeded(click)
    assert seeded("state.data.projects.map(p => [p.open, p.folders.map(f => f.open)])") == [[True, [True]]]
    assert seeded(title) == "Collapse all"


def test_the_project_row_opens_its_folder_and_nothing_else(seeded, tmp_path, monkeypatch):
    opened = []
    monkeypatch.setattr("os.startfile", opened.append)
    assert seeded("[...$('tree').querySelector('.row.project').querySelectorAll('button')].map(b => b.classList[1])") == [
        "i-plus", "i-folder", "i-play", "i-more"]
    seeded("$('tree').querySelector('.row.project .i-folder').click()")
    assert wait_until(lambda: opened == [str(tmp_path)]), opened
    (tmp_path / "run.bat").write_text("")
    assert seeded(f"api.project.openFolder({json.dumps(str(tmp_path / 'run.bat'))})") == "cwd_missing"
    assert len(opened) == 1
