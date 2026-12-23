"""The public landing page (``index.html`` at the root of the repository)."""

import re
from pathlib import Path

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
        const box = app.document.getElementById("v3Dialog");
        ({{ open: box.open, focusInside: box.contains(app.document.activeElement),
           position: app.getComputedStyle(box).position }})
    """)

    assert state == {"open": True, "focusInside": False, "position": "fixed"}
