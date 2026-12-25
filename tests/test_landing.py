"""The public landing page (``index.html`` at the root of the repository)."""

import json
import re
from pathlib import Path

import pytest
from PySide6.QtCore import QUrl
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView

from helpers import run_js, wait_until

PAGE = Path(__file__).resolve().parent.parent / "index.html"
REPOSITORY = "https://github.com/enzoschitini/bottega"


def markup() -> str:
    """The page without its scripts, which include the source of the embedded demo."""
    return re.sub(r"<script\b.*?</script>", "", PAGE.read_text(encoding="utf-8"), flags=re.S)


def test_no_link_is_a_placeholder():
    html = markup()
    assert 'href="#"' not in html
    assert "data-fake" not in html


def test_previous_versions_link_is_gone():
    assert 'data-t="older"' not in markup()


def test_project_and_legal_links_point_to_the_repository():
    links = dict(
        (key, url)
        for url, key in re.findall(r'<a href="([^"]+)"[^>]*data-t="(foot\w+)"', markup())
    )
    assert links == {
        "footDocs": f"{REPOSITORY}#readme",
        "footChanges": f"{REPOSITORY}/commits/main",
        "footReport": f"{REPOSITORY}/issues/new",
        "footLicense": f"{REPOSITORY}/blob/main/LICENSE",
        "footPrivacy": f"{REPOSITORY}#seus-dados",
    }


def test_hero_demo_dialog_does_not_take_the_focus(qtbot):
    """A focused field inside the demo makes some browsers scroll the page back up to it."""
    view = QWebEngineView()
    profile = QWebEngineProfile(view)  # off the record
    view.setPage(QWebEnginePage(profile, view))
    view.page().console = []  # expected by run_js
    qtbot.addWidget(view)
    view.resize(390, 800)
    with qtbot.waitSignal(view.loadFinished, timeout=20_000):
        view.load(QUrl.fromLocalFile(str(PAGE)))
    view.show()
    hero = "document.getElementById('heroApp').contentWindow"
    assert wait_until(lambda: run_js(view, f"typeof {hero}?.showReport === 'function'"), 20)

    state = run_js(view, f"""
        const app = {hero};
        app.showReport({{ text: "report", n: 0 }});
        const box = app.document.getElementById("toolDialog");
        ({{ open: box.open, focusInside: box.contains(app.document.activeElement),
           position: app.getComputedStyle(box).position }})
    """)

    assert state == {"open": True, "focusInside": False, "position": "fixed"}


@pytest.fixture
def demo(qtbot):
    """The "try it" copy of the application inside the landing page. Returns ``ask(script)``."""
    view = QWebEngineView()
    profile = QWebEngineProfile(view)  # off the record
    view.setPage(QWebEnginePage(profile, view))
    view.page().console = []  # expected by run_js
    qtbot.addWidget(view)
    view.resize(1280, 900)
    with qtbot.waitSignal(view.loadFinished, timeout=20_000):
        view.load(QUrl.fromLocalFile(str(PAGE)))
    view.show()
    run_js(view, "document.getElementById('reset').click()")
    app = "document.getElementById('app').contentWindow"
    assert wait_until(lambda: run_js(view, f"typeof {app}?.siteSync === 'function'"), 20)

    def ask(script):
        return run_js(view, f"{app}.eval({json.dumps(script)})")

    return ask


def test_demo_sidebar_shows_totals_and_collapses_everything(demo):
    assert demo("document.getElementById('sideHead').textContent") == "3 projects · 13 items"
    demo("document.querySelector('#sideHead button').click()")
    assert demo("document.querySelectorAll('#tree .row.item').length") == 0


def test_demo_has_saved_terminals_and_descriptions(demo):
    assert demo("[...document.querySelectorAll('#cmdDialog input[name=kind]')].map(i => i.value)") == [
        "command", "request", "terminal"]
    assert demo("!!document.querySelector('#cmdDialog input[name=desc]')")
    assert demo("""
        [...document.querySelectorAll('#tree .row.terminal')][0].click();
        [currentTab().kind, document.querySelector('#cmdline').textContent]
    """) == ["terminal", "online-store C:\\repos\\online-store"]


def test_demo_creates_a_terminal_item(demo):
    assert demo("""
        document.querySelector('.side-foot [data-do="command"]').click();
        const form = document.getElementById('cmdForm');
        const radio = form.querySelector('input[value=terminal]');
        radio.checked = true; radio.dispatchEvent(new Event('change', { bubbles: true }));
        form.elements.name.value = 'Scratch';
        form.elements.desc.value = 'For quick checks';
        const hidden = form.elements.cmd.closest('label').hidden;
        form.requestSubmit();
        const row = [...document.querySelectorAll('#tree .row.terminal')].find(n => n.textContent.includes('Scratch'));
        [hidden, row.querySelector('small').textContent]
    """) == [True, "For quick checks"]


def test_demo_new_terminal_opens_in_the_project_or_at_the_root(demo):
    demo("newSession()")
    assert demo("currentTab().cwd") == "C:\\"
    demo("openItem(state.data.projects[1].commands[0].id); document.querySelector('[data-do=new]').click()")
    assert demo("currentTab().cwd") == "C:\\repos\\company-blog"


def test_demo_has_agents_that_answer(demo, qtbot):
    assert demo("[...document.querySelectorAll('#home .switch button')].map(b => b.textContent)") == [
        "Processes", "Agents", "Metrics"]
    assert wait_until(lambda: demo("agents.map(a => a.status).sort().join()") == "idle,review,waiting", 10)
    demo("openAgent('g3'); say(agents.find(a => a.id === 'g3'), 'hello')")
    assert wait_until(lambda: demo("!!document.querySelector('.ag-ask')"), 10)
    demo("document.querySelector('.ag-ask .solid').click()")
    assert wait_until(lambda: demo("document.querySelector('.ag-body').textContent.includes('28 tests passed')"), 10)


def test_demo_settings_is_a_screen_with_the_new_options(demo):
    state = demo("""
        document.querySelector('.side-foot [data-do=settings]').click();
        const screen = document.getElementById('setDialog'), form = document.getElementById('setForm');
        const names = ['onClose', 'radius', 'controls', 'cpu', 'mem', 'gpu', 'awake'];
        ({ tag: screen.tagName, open: !screen.hidden, all: names.every(n => !!form.elements[n]),
           close: form.elements.onClose.value })
    """)
    assert state == {"tag": "DIV", "open": True, "all": True, "close": "quit"}
    assert demo("""
        const form = document.getElementById('setForm');
        form.elements.controls.value = 'windows';
        form.elements.controls.dispatchEvent(new Event('change', { bubbles: true }));
        [document.documentElement.dataset.controls, getComputedStyle(document.querySelector('.winbtns')).display]
    """) == ["windows", "flex"]


def test_demo_status_bar_has_meters_and_the_coffee_cup(demo):
    assert demo("[...document.querySelectorAll('#statusBar .value')].map(n => /^\\d+%$/.test(n.textContent))") == [
        True, True, True]
    demo("document.getElementById('awakeBtn').click()")
    assert wait_until(lambda: demo("document.getElementById('awakeBtn').getAttribute('aria-pressed')") == "true", 5)


def test_demo_tabs_scroll_without_overlapping(demo):
    demo("for (let i = 0; i < 14; i++) newSession()")
    state = demo("""
        const strip = document.querySelector('#tabs .strip');
        ({ scrolls: strip.scrollWidth > strip.clientWidth,
           clear: strip.getBoundingClientRect().right <= document.querySelector('.close-all').getBoundingClientRect().left })
    """)
    assert state == {"scrolls": True, "clear": True}


def test_closing_answer_matches_the_application():
    source = PAGE.read_text(encoding="utf-8")
    assert "By default it goes to the tray" not in source


def test_demo_tab_changes_do_not_move_the_page(demo):
    """Revealing the active tab must scroll the strip only, never the landing page around it."""
    state = demo("""
        for (let i = 0; i < 14; i++) newSession();
        parent.document.documentElement.style.scrollBehavior = 'auto';
        parent.scrollTo(0, 0);
        go(tabs[0].id);
        go(tabs.at(-1).id);
        const strip = document.querySelector('#tabs .strip');
        const box = strip.getBoundingClientRect(), tab = strip.querySelector('.tab.on').getBoundingClientRect();
        ({ page: parent.scrollY, visible: tab.left >= box.left - 2 && tab.right <= box.right + 2 })
    """)
    assert state == {"page": 0, "visible": True}


def test_demo_open_settings_follow_the_language_of_the_page(demo):
    assert demo("""
        actions.settings();
        siteSync('pt', 'light');
        const form = document.getElementById('setForm');
        const screen = document.getElementById('setDialog').getBoundingClientRect();
        [form.elements.lang.value, form.elements.theme.value,
         screen.bottom <= document.querySelector('.status').getBoundingClientRect().top + 1]
    """) == ["pt", "light", True]


def test_reveal_animation_plays_again_on_every_way_down(qtbot):
    view = QWebEngineView()
    profile = QWebEngineProfile(view)  # off the record
    view.setPage(QWebEnginePage(profile, view))
    view.page().console = []  # expected by run_js
    qtbot.addWidget(view)
    view.resize(1280, 900)
    with qtbot.waitSignal(view.loadFinished, timeout=20_000):
        view.load(QUrl.fromLocalFile(str(PAGE)))
    view.show()
    run_js(view, "document.documentElement.style.scrollBehavior = 'auto'")
    block = "document.querySelector('.extras')"
    shown = f"{block}.classList.contains('in')"
    to_block = f"scrollTo(0, {block}.getBoundingClientRect().top + scrollY - 200)"

    run_js(view, to_block)
    assert wait_until(lambda: run_js(view, shown), 5)

    run_js(view, "scrollTo(0, 0)")  # back up: the block is below the screen again
    assert wait_until(lambda: not run_js(view, shown), 5)

    run_js(view, to_block)
    assert wait_until(lambda: run_js(view, shown), 5)

    run_js(view, "scrollTo(0, document.body.scrollHeight)")  # past it: nothing is rearmed
    qtbot.wait(500)
    assert run_js(view, shown)


def test_the_demo_at_the_top_plays_to_the_end(qtbot):
    """It presses the buttons of the app by itself: one that moved would stop it without a sound."""
    view = QWebEngineView()
    profile = QWebEngineProfile(view)  # off the record
    view.setPage(QWebEnginePage(profile, view))
    view.page().console = []  # expected by run_js
    qtbot.addWidget(view)
    view.resize(1280, 900)
    with qtbot.waitSignal(view.loadFinished, timeout=20_000):
        view.load(QUrl.fromLocalFile(str(PAGE)))
    view.show()
    board = "!!document.getElementById('heroApp').contentWindow.document.querySelector('.ag-board')"
    assert wait_until(lambda: run_js(view, board), 60, 0.5)
