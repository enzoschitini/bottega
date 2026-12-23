import pytest

from helpers import wait_until

TOGGLE = "openSettings(); if ($('setForm').elements.{name}.checked !== {on}) $('setForm').elements.{name}.click()"
SHOWN = "!!document.querySelector('.status [data-item={}]').getClientRects().length"
VALUES = "['cpu','mem','gpu'].map(n => document.querySelector(`.status [data-item=${n}] .value`).textContent)"
PRESSED = "$('awakeBtn').getAttribute('aria-pressed')"


@pytest.fixture
def toggle(js):
    return lambda name, on: js(TOGGLE.format(name=name, on="true" if on else "false"))


@pytest.fixture
def stub(js, toggle):
    """Stops the polling, replaces the bridge and makes the interval short."""
    def install(stats):
        for name in ("cpu", "mem", "gpu"):
            toggle(name, False)
        js("new Promise(done => setTimeout(done, 100))")  # a call in flight ends
        js(f"window.calls = 0; STATS_EVERY_MS = 20; api.system.stats = () => {{ calls++; return {stats}; }}; 0")

    return install


def test_the_four_items_are_there(js):
    for name in ("cpu", "mem", "gpu", "awake"):
        assert js(SHOWN.format(name)) is True, name
    assert js("Array.from(document.querySelectorAll('.status [data-item] svg')).length") == 4


def test_values_and_unknown_values(js, stub, toggle):
    stub("Promise.resolve({cpu: 12.6, mem: 48, gpu: null})")
    for name in ("cpu", "mem", "gpu"):
        toggle(name, True)
    assert wait_until(lambda: js(VALUES) == ["13%", "48%", "–"], 5)
    assert wait_until(lambda: js("calls") > 2, 5)


def test_calls_never_overlap(js, stub, toggle):
    stub("new Promise(done => window.answer = done)")
    toggle("cpu", True)
    toggle("mem", True)
    js("new Promise(done => setTimeout(done, 200))")
    assert js("calls") == 1
    js("answer({cpu: 1, mem: 2, gpu: 3})")
    assert wait_until(lambda: js("calls") == 2, 5)


def test_no_polling_while_every_metric_is_hidden(js, stub):
    stub("Promise.resolve({cpu: 1, mem: 2, gpu: 3})")
    js("new Promise(done => setTimeout(done, 200))")
    assert js("calls") == 0


def test_each_item_is_hidden_by_its_setting(js, toggle):
    for name in ("cpu", "mem", "gpu", "awake"):
        toggle(name, False)
        assert js(SHOWN.format(name)) is False, name
        assert js(f"state.data.settings.{name}") == "off"
        toggle(name, True)
        assert js(SHOWN.format(name)) is True, name


def test_coffee_cup_keeps_the_screen_on(js, toggle, reload):
    js("window.asked = []; api.system.keepAwake = on => { asked.push(on); return Promise.resolve(on); }; 0")
    assert js(PRESSED) == "false"
    js("$('awakeBtn').click()")
    assert wait_until(lambda: js(PRESSED) == "true", 5)
    on_title = js("$('awakeBtn').title")
    js("$('awakeBtn').click()")
    assert wait_until(lambda: js(PRESSED) == "false", 5)
    assert js("$('awakeBtn').title") != on_title
    assert js("asked") == [True, False]
    js("$('awakeBtn').click()")
    assert wait_until(lambda: js(PRESSED) == "true", 5)
    toggle("awake", False)  # without the cup there would be no way to turn it off
    assert wait_until(lambda: js("asked") == [True, False, True, False], 5)
    assert js(PRESSED) == "false"
    reload()
    assert js(PRESSED) == "false"


def test_a_refusal_is_reported(js):
    js("api.system.keepAwake = () => Promise.resolve(false); $('awakeBtn').click()")
    assert wait_until(lambda: js("$('notice').hidden") is False, 5)
    assert js(PRESSED) == "false"


def test_the_status_texts_of_the_tabs_stay(js):
    assert js("[$('statusL').textContent, $('statusR').textContent]") == ["No open session", "0 running"]
