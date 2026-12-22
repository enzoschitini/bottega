"""Shared fixtures.

``page``      the web view with the interface loaded and connected to the bridges
``js``        ``js(script)`` runs in the page and returns the result (Promises are awaited)
``reload``    ``reload()`` flushes pending saves and loads the page again
``data_dir``  the temporary ``BOTTEGA_DATA_DIR`` of the test (set for every test)
"""

import os
from pathlib import Path

# Headless by default; export QT_QPA_PLATFORM=windows to watch the window.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# Offscreen has no usable GPU: Chromium loses the context and the run can hang.
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")
(Path(__file__).resolve().parent.parent / ".cache").mkdir(exist_ok=True)

import pytest  # noqa: E402

# Must be imported before pytest-qt creates the QApplication (QtWebEngine requirement).
from bottega import app as bottega_app  # noqa: E402
from bottega import dialogs  # noqa: E402

from helpers import page_is_ready, run_js, wait_until  # noqa: E402

bottega_app.prepare_environment()


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch) -> Path:
    """No test ever touches the real data."""
    path = tmp_path / "data"
    monkeypatch.setenv("BOTTEGA_DATA_DIR", str(path))
    return path


@pytest.fixture(autouse=True)
def no_real_dialogs(monkeypatch):
    """A file dialog would block the run: every one is cancelled before it appears."""
    monkeypatch.setattr(dialogs, "_show", lambda dialog, owner: False)


def _wait_ready(view):
    assert wait_until(lambda: page_is_ready(view), 20), (
        f"interface did not start; console: {view.page().console}"
    )


@pytest.fixture
def page(qtbot, data_dir):
    view = bottega_app.create_view(str(data_dir))
    view.resize(1100, 720)
    view.show()
    _wait_ready(view)
    yield view
    bottega_app.dispose_view(view)


@pytest.fixture
def js(page):
    return lambda script, timeout=10.0: run_js(page, script, timeout)


@pytest.fixture
def reload(page):
    def _reload():
        run_js(page, "flushSave()")
        run_js(page, "window.appReady = false")
        page.reload()
        _wait_ready(page)

    return _reload
