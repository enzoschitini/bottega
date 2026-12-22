import pytest

from helpers import wait_until

CHANGE = """(() => {{ const field = $('setForm').elements[{name!r}]; field.value = {value!r};
  field.dispatchEvent(new Event('change', {{bubbles: true}})); }})()"""


@pytest.fixture
def choose(js):
    js("openSettings()")
    return lambda name, value: js(CHANGE.format(name=name, value=value))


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
    reload()
    assert js("[document.documentElement.lang, document.documentElement.dataset.theme]") == ["it", "light"]
    js("openSettings()")
    assert js("['lang','theme','shell','size','onClose'].map(n => $('setForm').elements[n].value)") == [
        "it", "light", "PowerShell", "17", "tray"]


def test_python_is_told_about_the_settings(page, choose):
    controller = page.bridges["windowApi"].controller
    choose("lang", "it")
    choose("onClose", "quit")
    assert wait_until(lambda: controller.on_close == "quit" and controller.lang == "it", 5)


def test_only_installed_shells_are_offered(js):
    options = "Array.from($('setForm').elements.shell.options, o => o.value)"
    js("state.shells = ['PowerShell', 'CMD']; openSettings()")
    assert js(options) == ["PowerShell", "CMD"]


def test_a_default_shell_that_is_gone_is_replaced(js):
    js("state.data.settings.shell = 'Git Bash'; state.shells = ['PowerShell', 'CMD']; openSettings()")
    assert js("[state.data.settings.shell, $('setForm').elements.shell.value]") == ["PowerShell", "PowerShell"]
