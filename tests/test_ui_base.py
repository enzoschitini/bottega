import pytest

from helpers import wait_until

# One project with a pinned command and a request, as the sidebar would save it.
# Sessions opened by these tests use CMD: an interactive PowerShell is never started.
SEED = """state.data.settings.shell = 'CMD'; state.data.projects = [{id:'p', name:'Proj', path:'C:/', base:'http://127.0.0.1:8000', open:true,
  folders:[],
  commands:[{id:'c', name:'Lister', cmd:'dir', shell:'CMD', sub:'', port:null, fav:true, folder:null}],
  requests:[{id:'r', name:'Users', method:'GET', url:'{{base}}/users', headers:'', body:'', folder:null}]}];
  render()"""

KEY = """(target => {{ const e = new KeyboardEvent('keydown', {{key:{key!r}, ctrlKey:true, shiftKey:{shift},
  bubbles:true, cancelable:true}}); target.dispatchEvent(e); return e.defaultPrevented; }})({target})"""


def press(js, key, shift=False, target="document.body"):
    return js(KEY.format(key=key, shift="true" if shift else "false", target=target))


@pytest.fixture
def seeded(js):
    js(SEED)
    return js


def test_starts_empty_in_english(js):
    assert js("state.data.projects.length") == 0
    assert js("document.documentElement.lang") == "en"


def test_click_opens_without_running(seeded):
    seeded("openItem('c')")
    assert seeded("tabs[0].state") == "idle"
    assert seeded("tabs[0].kind") == "command"
    assert seeded("document.querySelector('#views input').value") == "dir"


def test_names_are_text_not_html(js):
    js("state.data.projects=[{id:'p',name:'<img id=x src=y>',path:'',base:'',open:true,folders:[],commands:[],requests:[]}]; render()")
    assert js("document.getElementById('x')") is None


def test_interface_loads_without_errors(page, seeded):
    seeded("openItem('c'); openItem('r'); newSession(); openSettings()")
    assert [line for line in page.page().console if line.startswith("Error")] == []


def test_each_tab_keeps_its_element(seeded):
    seeded("openItem('c'); window.first = tabs[0].element; openItem('r'); newSession(); openItem('c')")
    assert seeded("tabs.length") == 3
    assert seeded("tabs[0].element === window.first && window.first.isConnected") is True
    assert seeded("tabs.map(t => t.element.hidden)") == [False, True, True]


def test_views_are_replaceable(seeded):
    seeded("""window.calls = []; registerView('command', {
        create: tab => { calls.push('create'); return el('div'); },
        show: () => calls.push('show'), focus: () => calls.push('focus'),
        destroy: () => calls.push('destroy')});
        openItem('c'); render(); closeTab('c')""")
    assert seeded("calls") == ["create", "show", "focus", "destroy"]


def test_closing_and_history(seeded):
    seeded("openItem('c'); openItem('r')")
    seeded("actions.back()")
    assert seeded("active") == "c"
    seeded("actions.fwd()")
    assert seeded("active") == "r"
    seeded("closeTab('r')")
    assert seeded("[active, tabs.length]") == ["c", 1]


def test_tabs_of_deleted_items_are_closed(seeded):
    seeded("openItem('c'); state.data.projects = []; render()")
    assert seeded("tabs.length") == 0


def test_favorites_and_home(seeded):
    assert seeded("document.querySelector('#favs .fav button').textContent") == "Lister"
    assert seeded("document.querySelector('#home tbody code').textContent") == "dir"
    seeded("document.querySelector('#favs .fav button').click()")
    assert seeded("[tabs[0].id, tabs[0].state]") == ["c", "idle"]


def test_search_finds_commands_and_requests(seeded):
    assert press(seeded, "k") is True
    assert seeded("document.getElementById('searchDialog').open") is True
    assert seeded("document.querySelectorAll('#results .row').length") == 2
    seeded("$('q').value = 'users'; $('q').dispatchEvent(new Event('input'))")
    seeded("$('q').dispatchEvent(new KeyboardEvent('keydown', {key:'Enter', bubbles:true}))")
    assert seeded("[active, document.getElementById('searchDialog').open]") == ["r", False]
    seeded("actions.search(); $('q').value = 'zzz'; $('q').dispatchEvent(new Event('input'))")
    assert seeded("$('results').textContent") == "Nothing matches that text."


def test_shortcuts_win_over_the_terminal(seeded):
    seeded("""openItem('c'); window.seen = 0;
        document.querySelector('#views input').addEventListener('keydown', e => { seen++; e.stopPropagation(); })""")
    assert press(seeded, "b", target="document.querySelector('#views input')") is True
    assert seeded("$('app').classList.contains('closed')") is True
    assert seeded("seen") == 0
    press(seeded, "T", shift=True)
    assert seeded("tabs.at(-1).kind") == "session"
    press(seeded, ",")
    assert seeded("$('setDialog').open") is True


def test_ctrl_enter_submits_the_request(seeded):
    seeded("""window.sent = 0; registerView('request', {create: () => el('div'), submit: () => sent++});
        openItem('r')""")
    press(seeded, "Enter")
    seeded("restartCommand('r')")
    assert seeded("sent") == 2


def test_play_runs_and_reports_errors(seeded):
    seeded("runCommand('c')")
    # The placeholder bridge cannot start anything yet: the tab must show the failure.
    assert wait_until(lambda: seeded("tabs[0].state") in ("fail", "done"))


def test_changes_are_saved_and_survive_a_reload(seeded, reload, js):
    seeded("save()")
    reload()
    assert js("state.data.projects[0].commands[0].name") == "Lister"


def test_new_project_and_command_through_the_dialogs(js):
    js("actions.project(); $('projForm').elements.name.value = 'P'; $('projForm').elements.path.value = 'C:/x'")
    js("$('projForm').requestSubmit()")
    js("actions.command(); const f = $('cmdForm'); f.elements.name.value = 'N'; f.elements.cmd.value = 'echo 1';"
       "f.elements.sub.value = '/a/b/'; f.requestSubmit()")
    command = js("state.data.projects[0].commands[0]")
    assert command["sub"] == "a\\b" and command["shell"] == "PowerShell" and command["port"] is None
    assert len(command["id"]) == 32


def test_folders_in_the_sidebar(seeded):
    seeded("window.confirm = () => true")
    seeded("document.querySelector('#tree .row.project .i-more').click()")
    seeded("[...document.querySelectorAll('.menu button')].find(b => b.textContent === 'New folder').click()")
    assert seeded("state.data.projects[0].folders[0].name") == "New folder"
    assert seeded("document.activeElement.closest('#tree') !== null") is True


def test_language_theme_and_size(seeded):
    seeded("actions.settings(); const f = $('setForm');"
           "f.elements.lang.value = 'it'; f.elements.lang.dispatchEvent(new Event('change', {bubbles:true}));"
           "f.elements.size.value = '17'; f.elements.size.dispatchEvent(new Event('change', {bubbles:true}))")
    assert seeded("document.documentElement.lang") == "it"
    assert seeded("document.querySelector('#setDialog h2').textContent") == "Impostazioni"
    assert seeded("document.documentElement.style.getPropertyValue('--term-size')") == "17px"
    seeded("actions.theme()")
    assert seeded("document.documentElement.dataset.theme") == "light"


def test_every_text_exists_in_three_languages(js):
    assert js("Object.entries(TEXT).filter(([k, v]) => v.length !== 3 || v.some(s => !s)).map(([k]) => k)") == []
    for key in ["exportData", "importData", "confirmImport", "cwd_missing", "cwd_unc", "shell_missing", "start_failed",
                "save_failed", "request_failed", "dataRecovered", "import_invalid", "truncated"]:
        assert js(f"key => 0, TEXT[{key!r}] !== undefined") is True, key
    assert js("t('request_failed', {x: 'boom'})") == "Request failed: boom"


def test_no_interactive_powershell_is_opened_here(seeded):
    seeded("newSession()")
    assert seeded("tabs.at(-1).shell") == "CMD"


def test_restarting_twice_in_a_row_starts_once(seeded):
    seeded("""window.started = 0; window.stops = [];
        startProcess = tab => { started++; tab.state = 'run'; };
        stopProcess = () => new Promise(done => stops.push(done));
        openItem('c'); tabs[0].state = 'run'; restartCommand('c'); restartCommand('c'); 0""")
    assert seeded("stops.length") == 1
    seeded("stops[0]()")
    assert seeded("started") == 1
    seeded("restartCommand('c'); 0")  # the guard ends with the restart
    assert seeded("stops.length") == 2


@pytest.mark.parametrize("meanwhile", ["closeTab('c')", "closeTab('c'); openItem('c')", "state.data.projects = []"])
def test_restart_gives_up_if_the_tab_or_command_is_gone(seeded, meanwhile):
    seeded("""window.started = 0; window.stops = []; window.realStop = stopProcess;
        startProcess = () => started++;
        stopProcess = () => new Promise(done => stops.push(done));
        openItem('c'); window.pending = restartCommand('c'); 0""")
    seeded(f"stopProcess = () => Promise.resolve(); {meanwhile}")
    seeded("stops[0](); pending")
    assert seeded("started") == 0
