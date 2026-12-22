"""Helpers shared by every test module (``from helpers import wait_until``)."""

import json
import socket
import time

from PySide6.QtCore import QCoreApplication
from PySide6.QtTest import QTest


def wait_until(condition, timeout: float = 10.0, interval: float = 0.02) -> bool:
    """Poll ``condition`` until it is truthy, keeping Qt events flowing. False on timeout."""
    deadline = time.monotonic() + timeout
    while True:
        if condition():
            return True
        if time.monotonic() >= deadline:
            return False
        if QCoreApplication.instance():
            QTest.qWait(int(interval * 1000))
        else:
            time.sleep(interval)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def port_open(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.2)
        return s.connect_ex(("127.0.0.1", port)) == 0


def _run(view, script: str, timeout: float):
    result = []
    view.page().runJavaScript(script, 0, result.append)
    assert wait_until(lambda: result, timeout, 0.005), "the page did not answer"
    return result[0]


def page_is_ready(view) -> bool:
    """True once the interface has connected to the bridges (safe while still loading)."""
    return _run(view, "window.appReady === true", 10) is True


def run_js(view, script: str, timeout: float = 10.0):
    """Run ``script`` in the page and return its value, awaiting Promises.

    The value travels as JSON: ``undefined`` comes back as ``None`` and DOM nodes as ``{}``.
    """
    key = f"t{time.monotonic_ns()}"
    _run(view, f"""
        (window.__results ||= {{}});
        (async () => {{
          try {{
            const value = await (0, eval)({json.dumps(script)});
            window.__results.{key} = JSON.stringify({{ value }});
          }} catch (error) {{
            window.__results.{key} = JSON.stringify({{ error: String(error && error.stack || error) }});
          }}
        }})();
        0""", timeout)
    answer = []

    def ready():
        answer[:] = [_run(view, f"window.__results.{key} || ''", timeout)]
        return answer[0]

    assert wait_until(ready, timeout, 0.005), f"script did not finish: {script}"
    payload = json.loads(answer[0])
    assert "error" not in payload, f"JavaScript error in {script!r}:\n{payload.get('error')}"
    return payload.get("value")
