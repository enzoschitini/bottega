import pytest

from helpers import wait_until

CHANGE = """(() => {{ const field = $('setForm').elements[{name!r}]; field.value = {value!r};
  field.dispatchEvent(new Event('change', {{bubbles: true}})); }})()"""

SEED = """state.data.settings.shell = 'CMD'; state.data.projects = [{id:'p', name:'Proj', path:'C:/', base:'http://127.0.0.1:8000', open:true,
  folders:[],
  commands:[{id:'c', name:'Lister', cmd:'dir', shell:'CMD', sub:'', port:null, fav:true, folder:null}],
  requests:[{id:'r', name:'Users', method:'GET', url:'{{base}}/users', headers:'', body:'', folder:null}]}];
  render()"""

ESCAPE = "document.body.dispatchEvent(new KeyboardEvent('keydown', {key:'Escape', bubbles:true, cancelable:true}))"
SHOWN = "selector => !!document.querySelector(selector).getClientRects().length"


@pytest.fixture
def choose(js):
    js("openSettings()")
    return lambda name, value: js(CHANGE.format(name=name, value=value))


@pytest.fixture
def seeded(js):
    js(SEED)
    return js


def shown(js, selector):
    return js(f"({SHOWN})({selector!r})")


def test_settings_is_a_screen_inside_the_app(js):
    js("openSettings()")
    assert js("$('setDialog').open") is True
    assert js("$('setDialog').tagName") == "DIV"
    assert js("$('setDialog').closest('#app') !== null && document.querySelector('dialog[open]') === null") is True
    assert js("document.querySelectorAll('#setDialog section h3').length") == 5


def test_every_option_has_an_explanation(js):
    js("openSettings()")
    assert js("Array.from(document.querySelectorAll('#setDialog .option')).filter(o => !o.querySelector('small').textContent)"
              ".length") == 0
    assert js("Array.from($('setForm').elements, f => f.name).filter(Boolean)") == [
        "lang", "shell", "onClose", "theme", "size", "radius", "controls", "cpu", "mem", "gpu", "awake",
        "agentMode", "agentModel", "agentEffort",
        "agentNotify", "agentSound", "agentVolume", "agentMarkdown"]


def test_close_button_and_escape_leave_the_screen(js):
    js("openSettings()")
    js("$('setClose').click()")
    assert js("$('setDialog').open") is False
    js("openSettings()")
    js(ESCAPE)
    assert js("$('setDialog').open") is False


def test_escape_closes_a_dialog_on_top_first(seeded):
    seeded("openSettings(); actions.search()")
    seeded(ESCAPE)  # a synthetic key does not close the dialog, and must not close the screen
    assert seeded("$('setDialog').open") is True


def test_the_terminals_are_kept(seeded):
    seeded("openItem('c'); window.first = tabs[0].element; window.term = tabs[0].io.term; openSettings()")
    assert seeded("$('views').inert && $('setDialog').open") is True
    seeded("$('setClose').click()")
    assert seeded("tabs[0].element === window.first && window.first.isConnected && tabs[0].io.term === window.term") is True
    assert seeded("$('views').inert || $('home').inert") is False
    assert seeded("active") == "c"


@pytest.mark.parametrize("leave", [
    "document.querySelector('#tree .row.item').click()",
    "document.querySelector('#tree .row.project').click()",
    "document.querySelector('#favs .fav button').click()",
    "actions.home()",
    "openItem('c')",
])
def test_choosing_something_leaves_the_screen(seeded, leave):
    seeded("openItem('r'); openSettings()")
    seeded(leave)
    assert seeded("$('setDialog').open") is False


def test_tab_keys_do_nothing_behind_the_screen(seeded):
    seeded("openItem('c'); openSettings()")
    for key in "twr":
        seeded(f"window.dispatchEvent(new KeyboardEvent('keydown', {{key:'{key}', ctrlKey:true, cancelable:true}}))")
    assert seeded("[$('setDialog').open, tabs.length, tabs[0].state]") == [True, 1, "idle"]


def test_language_changes_the_document_and_the_title(js, choose):
    choose("lang", "it")
    assert js("document.documentElement.lang") == "it"
    assert js("document.querySelector('#setDialog h2').textContent") == "Impostazioni"
    choose("lang", "pt")
    assert js("document.documentElement.lang") == "pt-BR"
    assert js("document.querySelector('#setDialog h2').textContent") == "Configurações"


def test_preferences_survive_a_reload(js, choose, reload):
    choose("lang", "it")
    choose("theme", "light")
    choose("size", "17")
    choose("onClose", "tray")
    choose("radius", "24")
    choose("controls", "windows")
    js("$('setForm').elements.gpu.click()")
    reload()
    assert js("[document.documentElement.lang, document.documentElement.dataset.theme]") == ["it", "light"]
    js("openSettings()")
    assert js("['lang','theme','shell','size','onClose','radius','controls'].map(n => $('setForm').elements[n].value)") == [
        "it", "light", "PowerShell", "17", "tray", "24", "windows"]
    assert js("['cpu','mem','gpu','awake'].map(n => $('setForm').elements[n].checked)") == [True, True, False, True]
    assert js("state.data.settings.gpu") == "off"


def test_the_form_follows_the_theme_button(js, choose):
    js("actions.theme()")
    assert js("$('setForm').elements.theme.value") == "light"


def test_python_is_told_about_the_settings(page, choose):
    controller = page.bridges["windowApi"].controller
    choose("lang", "it")
    choose("onClose", "tray")
    assert wait_until(lambda: controller.on_close == "tray" and controller.lang == "it", 5)


def test_only_installed_shells_are_offered(js):
    options = "Array.from($('setForm').elements.shell.options, o => o.value)"
    js("state.shells = ['PowerShell', 'CMD']; openSettings()")
    assert js(options) == ["PowerShell", "CMD"]


def test_a_default_shell_that_is_gone_is_replaced(js):
    js("state.data.settings.shell = 'Git Bash'; state.shells = ['PowerShell', 'CMD']; openSettings()")
    assert js("[state.data.settings.shell, $('setForm').elements.shell.value]") == ["PowerShell", "PowerShell"]


def test_corner_roundness(js, choose):
    radius = "getComputedStyle($('app')).borderTopLeftRadius"
    assert js(radius) == "12px"
    choose("radius", "24")
    assert js(radius) == "24px"
    assert js("getComputedStyle($('app')).overflow") == "hidden"
    assert js("[document.documentElement, document.body].map(n => getComputedStyle(n).backgroundColor)") == [
        "rgba(0, 0, 0, 0)"] * 2
    js("setMaximized(true)")
    assert js(radius) == "0px"
    js("setMaximized(false)")
    assert js(radius) == "24px"
    choose("radius", "0")
    assert js(radius) == "0px"


def test_window_buttons_in_the_two_styles(js, choose):
    assert [shown(js, ".lights"), shown(js, ".winbtns")] == [True, False]
    choose("controls", "windows")
    assert [shown(js, ".lights"), shown(js, ".winbtns")] == [False, True]
    assert js("Array.from(document.querySelectorAll('.winbtns button'), b => b.dataset.do)") == ["hide", "full", "close"]
    assert js("document.querySelector('.winbtns [data-do=close]').getBoundingClientRect().right > innerWidth - 2") is True
    js("""window.calls = []; for (const n of ['minimize', 'toggleMaximize', 'close'])
        api.windowApi[n] = () => calls.push(n);
        for (const b of document.querySelectorAll('.winbtns button')) b.click()""")
    assert wait_until(lambda: sorted(js("calls")) == ["close", "minimize", "toggleMaximize"], 5)
