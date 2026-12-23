"""The strip of tabs: it scrolls sideways when they do not fit, without covering the buttons."""

import pytest

from helpers import wait_until

MEASURE = """(() => {
  const strip = $('tabs').querySelector('.strip'), box = n => n.getBoundingClientRect();
  const on = strip.querySelector('.tab.on'), all = [...strip.querySelectorAll('.tab')];
  return {
    over: strip.scrollWidth - strip.clientWidth, at: strip.scrollLeft,
    bar: strip.offsetHeight - strip.clientHeight,
    narrowest: Math.min(...all.map(n => box(n).width)),
    covered: box(strip).right > box($('tabs').querySelector('.close-all')).left + 0.5,
    spilling: [...strip.querySelectorAll('.set')].some(s => s.scrollWidth > s.clientWidth + 1),
    onVisible: !!on && box(on).left >= box(strip).left - 1 && box(on).right <= box(strip).right + 1,
  };
})()"""


@pytest.fixture(params=[False, True], ids=["plain", "grouped"])
def many(js, request):
    js(f"prefs().grouped = {str(request.param).lower()}; for (let i = 0; i < 20; i++) newSession()")
    assert wait_until(lambda: js(MEASURE)["over"] > 0)
    return js


def test_tabs_keep_their_width_and_stay_inside_the_strip(many):
    state = many(MEASURE)
    assert state["narrowest"] >= 100
    assert not state["covered"] and not state["spilling"]
    assert state["bar"] == 0  # no scrollbar


def test_the_active_tab_is_brought_into_view(many):
    assert many(MEASURE)["onVisible"]  # the last one opened
    many("go('s1')")
    assert many(MEASURE)["onVisible"] and many(MEASURE)["at"] == 0


def test_the_wheel_scrolls_and_a_redraw_keeps_the_place(many):
    many("go('s1')")
    many("$('tabs').querySelector('.strip').dispatchEvent(new WheelEvent('wheel', {deltaY: 200, cancelable: true}))")
    assert many(MEASURE)["at"] == 200
    many("render()")
    assert many(MEASURE)["at"] == 200


def test_dragging_scrolls_without_selecting_the_tab_under_the_mouse(many):
    many("go('s1')")
    many("""(() => {
      const tab = $('tabs').querySelectorAll('.strip .tab')[2];
      const mouse = (node, type, x) => node.dispatchEvent(new MouseEvent(type, {bubbles: true, button: 0, clientX: x}));
      mouse(tab, 'mousedown', 500); mouse(document, 'mousemove', 380); mouse(document, 'mouseup', 380);
      tab.isConnected && mouse(tab, 'click', 380);
    })()""")
    assert many(MEASURE)["at"] == 120
    assert many("active") == "s1"
    many("$('tabs').querySelectorAll('.strip .tab')[2].click()")  # a plain click still works
    assert many("active") == "s3"


def test_few_tabs_fill_the_strip(js):
    js("newSession(); newSession()")
    state = js(MEASURE)
    assert state["over"] == 0 and state["narrowest"] > 200
