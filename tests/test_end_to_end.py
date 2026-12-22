"""The whole flow with the real parts: dialogs, store, terminal, port wait and request."""

import json
import sys

import pytest
from PySide6.QtWidgets import QSystemTrayIcon

from bottega import app as bottega_app

from helpers import free_port, page_is_ready, port_open, run_js, wait_until


@pytest.fixture
def view(qtbot, data_dir, monkeypatch):
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True))
    view = bottega_app.start(data_dir)
    assert wait_until(lambda: page_is_ready(view), 20), view.page().console
    yield view
    bottega_app.dispose_view(view)


def test_run_the_server_and_send_the_request_again(view, data_dir, tmp_path):
    js = lambda script: run_js(view, script)
    port = free_port()
    folder = tmp_path / "my project"
    folder.mkdir()
    (folder / "hello.txt").write_text("served-from-the-project", encoding="utf-8")
    command = f'"{sys.executable}" -m http.server {port} --bind 127.0.0.1'

    js(f"""actions.project(); const f = $('projForm').elements;
        f.name.value = 'E2E'; f.path.value = {json.dumps(str(folder))}; $('projForm').requestSubmit()""")
    js(f"""actions.command(); const f = $('cmdForm').elements;
        f.name.value = 'Server'; f.cmd.value = {json.dumps(command)}; f.shell.value = 'CMD';
        f.port.value = '{port}'; $('cmdForm').requestSubmit()""")
    command_id = js("state.data.projects[0].commands[0].id")
    js(f"""state.data.projects[0].base = 'http://127.0.0.1:{port}';
        editCommand(null, state.data.projects[0].id); const f = $('cmdForm').elements; f.kind.value = 'request';
        f.kind[1].dispatchEvent(new Event('change', {{bubbles: true}})); f.name.value = 'Hello'; $('cmdForm').requestSubmit()""")
    request_id = js("active")
    js(f"""const url = tabOf('{request_id}').element.querySelector('input.url');
        url.value = '{{{{base}}}}/hello.txt'; url.dispatchEvent(new Event('input'))""")
    assert not port_open(port)
    assert js(f"tabs.some(tab => tab.id === '{command_id}')") is False  # nothing ran by itself

    button = f"tabOf('{request_id}').element.querySelector('.res button.solid')"
    js(f"tabOf('{request_id}').element.querySelector('.send').click()")
    assert wait_until(lambda: js(f"!!{button}"), 15)
    js(f"{button}.click()")
    assert wait_until(lambda: js(f"tabOf('{request_id}').response?.status") == 200, 30), \
        js(f"tabOf('{request_id}').element.textContent")
    assert js(f"tabOf('{request_id}').response.body") == "served-from-the-project"
    assert js(f"tabOf('{command_id}').state") == "run"
    assert js("active") == request_id

    controller = view.bridges["windowApi"].controller
    quits = []
    controller._quit_app = lambda: quits.append(True)
    controller.quit()
    assert wait_until(lambda: quits, 5)
    assert wait_until(lambda: not port_open(port), 10)
    assert view.bridges["terminal"].manager.running_count() == 0
    stored = json.loads((data_dir / "data.json").read_text(encoding="utf-8"))
    assert stored["projects"][0]["requests"][0]["url"] == "{{base}}/hello.txt"
