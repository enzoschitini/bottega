import uuid

import pytest
from PySide6.QtCore import QLockFile
from PySide6.QtNetwork import QLocalServer

from bottega.window import single_instance
from helpers import wait_until

from test_window import make, quits, sessions, tray_available, window  # noqa: F401  (fixtures)


@pytest.fixture
def controller(window):
    return window[1]


@pytest.fixture
def name():
    # Unique, so a running Bottega or a parallel test run is never touched.
    return f"Bottega-test-{uuid.uuid4().hex}"


def actions(controller):
    return controller.tray.contextMenu().actions()


def test_second_instance_is_rejected(qtbot, name):
    first = single_instance(name)
    assert first
    assert single_instance(name) is None
    first.close()


def test_a_new_instance_can_start_after_the_first_is_gone(qtbot, name):
    single_instance(name).close()
    again = single_instance(name)
    assert again
    again.close()


def test_the_lock_rejects_an_instance_that_is_not_listening_yet(qtbot, name, data_dir):
    data_dir.mkdir()
    lock = QLockFile(str(data_dir / "bottega.lock"))
    assert lock.tryLock(0)
    assert single_instance(name) is None
    lock.unlock()


def test_copies_with_their_own_data_do_not_block_each_other(qtbot, name, tmp_path):
    first = single_instance(name, data_dir=tmp_path / "a")
    second = single_instance(name, data_dir=tmp_path / "b")
    assert first and second and first.serverName() != second.serverName()
    first.close()
    second.close()


def test_the_application_still_starts_if_it_cannot_listen(qtbot, name, monkeypatch, capsys):
    monkeypatch.setattr(QLocalServer, "listen", lambda self, _: False)
    server = single_instance(name)
    assert server is not None and "single instance" in capsys.readouterr().err
    assert single_instance(name) is None  # the lock still keeps a second one out


@pytest.mark.parametrize("watch_first", [True, False])
def test_second_instance_brings_the_first_to_the_front(window, name, watch_first):
    view, controller = window
    server = single_instance(name)
    controller.minimize()
    if watch_first:
        controller.watch_instance(server)
        assert single_instance(name) is None
    else:  # it arrived while the first one was still starting
        assert single_instance(name) is None
        server.waitForNewConnection(1000)
        controller.watch_instance(server)
    assert wait_until(view.isVisible, 2)
    server.close()


def test_tray_has_the_logo(controller):
    assert not controller.tray.icon().isNull()


@pytest.mark.parametrize("lang, labels", [
    ("en", ["Open", "Quit and stop all"]),
    ("it", ["Apri", "Esci e ferma tutto"]),
    ("pt", ["Abrir", "Sair e encerrar tudo"]),
])
def test_tray_menu_follows_language(controller, lang, labels):
    controller.apply_settings({"onClose": "tray", "lang": lang})
    assert [a.text() for a in actions(controller)] == labels


def test_tray_menu_opens_and_quits(window, sessions, quits):
    view, controller = window
    controller.minimize()
    open_action, quit_action = actions(controller)
    open_action.trigger()
    assert view.isVisible()
    quit_action.trigger()
    assert sessions.killed is True and quits == [True]


def test_tooltip_counts_the_running_commands(controller, sessions):
    controller.apply_settings({"onClose": "tray", "lang": "en"})
    assert controller.tray.toolTip() == "Bottega\nNo commands running."
    sessions.running = 1
    controller.refresh_tooltip()
    assert controller.tray.toolTip() == "Bottega\n1 command is still running."
    sessions.running = 3
    assert wait_until(lambda: "3 commands" in controller.tray.toolTip(), 3)
    controller.apply_settings({"onClose": "tray", "lang": "it"})
    assert controller.tray.toolTip() == "Bottega\n3 comandi sono ancora in esecuzione."
