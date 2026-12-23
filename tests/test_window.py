import pytest
from PySide6.QtCore import QRect, QSettings, Qt
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QWidget

from bottega.bridges.window import WindowBridge
from bottega.window import MIN_HEIGHT, MIN_WIDTH, WindowController
from helpers import wait_until


class FakeSessions:
    def __init__(self, running=0):
        self.running, self.killed = running, False

    def running_count(self):
        return self.running

    def kill_all(self):
        self.killed = True


class Quits(list):
    def __call__(self):
        self.append(True)


@pytest.fixture(autouse=True)
def tray_available(monkeypatch):
    """The offscreen platform has no system tray; Windows does."""
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True))


@pytest.fixture
def sessions():
    return FakeSessions()


@pytest.fixture
def quits():
    return Quits()


@pytest.fixture
def make(qtbot, data_dir, sessions, quits):
    """A controller over a plain widget, shown the way the application shows the view."""
    def _make(show=True):
        view = QWidget()
        qtbot.addWidget(view)
        controller = WindowController(view, sessions, data_dir=data_dir, quit_app=quits)
        view.resize(1100, 720)
        if show:
            view.show()
        return view, controller

    return _make


@pytest.fixture
def window(make):
    return make()


def test_window_has_no_frame_and_cannot_hide_the_buttons(window):
    view, _ = window
    assert view.windowFlags() & Qt.WindowType.FramelessWindowHint
    view.resize(100, 100)
    # Below 760 px the interface drops the three window buttons.
    assert MIN_WIDTH > 760 and (view.width(), view.height()) == (MIN_WIDTH, MIN_HEIGHT)


def test_close_to_tray_keeps_sessions(window, sessions, quits):
    view, controller = window
    controller.apply_settings({"onClose": "tray", "lang": "en"})
    controller.close()
    assert sessions.killed is False and not view.isVisible() and quits == []


def test_close_quit_kills_everything(window, sessions, quits):
    view, controller = window
    controller.apply_settings({"onClose": "quit", "lang": "en"})
    controller.close()
    assert sessions.killed is True and quits == [True] and not view.isVisible()


@pytest.mark.parametrize("on_close, killed", [("tray", False), ("quit", True)])
def test_alt_f4_follows_the_setting(window, sessions, on_close, killed):
    view, controller = window
    controller.apply_settings({"onClose": on_close, "lang": "en"})
    view.close()  # the same close event Alt+F4 produces
    assert not view.isVisible() and sessions.killed is killed


def test_yellow_button_always_goes_to_the_tray(window, sessions, quits):
    view, controller = window
    controller.apply_settings({"onClose": "quit", "lang": "en"})
    controller.minimize()
    assert not view.isVisible() and sessions.killed is False and quits == []


def test_explicit_quit_kills_even_in_tray_mode(window, sessions, quits):
    view, controller = window
    controller.quit()
    controller.quit()  # closing windows while quitting must not quit twice
    assert sessions.killed is True and quits == [True]


def test_works_before_the_terminal_exists(qtbot, data_dir, quits):
    view = QWidget()
    qtbot.addWidget(view)
    controller = WindowController(view, None, data_dir=data_dir, quit_app=quits)
    controller.quit()
    assert quits == [True]


def fills_screen(view):
    return view.geometry() == view.screen().availableGeometry()


def test_green_button_maximizes_and_restores(window):
    view, controller = window
    view.setGeometry(5, 40, 790, 500)  # the offscreen screen is 800x600
    controller.toggle_maximize()
    assert fills_screen(view)
    controller.toggle_maximize()
    assert view.geometry().getRect() == (5, 40, 790, 500)


def test_show_window_keeps_it_maximized(window):
    view, controller = window
    controller.toggle_maximize()
    controller.minimize()
    controller.show_window()
    assert view.isVisible() and fills_screen(view)


def test_maximized_by_windows_itself_is_restored(window):
    view, controller = window
    view.showMaximized()  # Win+Up
    controller.toggle_maximize()
    assert not view.isMaximized()


class FakeHandle:
    def __init__(self):
        self.calls = []

    def startSystemMove(self):
        self.calls.append("move")

    def startSystemResize(self, edges):
        self.calls.append(edges)


def test_drag_and_resize_are_handed_to_the_system(window, monkeypatch):
    view, controller = window
    handle = FakeHandle()
    monkeypatch.setattr(view, "windowHandle", lambda: handle)
    controller.start_drag()
    controller.start_resize("top-left")
    controller.start_resize("right")
    controller.start_resize("nonsense")
    assert handle.calls == ["move", Qt.Edge.TopEdge | Qt.Edge.LeftEdge, Qt.Edge.RightEdge]


def test_dragging_a_maximized_window_restores_it(window, monkeypatch):
    view, controller = window
    controller.toggle_maximize()
    handle = FakeHandle()
    monkeypatch.setattr(view, "windowHandle", lambda: handle)
    controller.start_resize("left")
    controller.start_drag()
    assert not fills_screen(view) and handle.calls == ["move"]


def test_size_and_position_are_remembered_in_the_data_folder(make, data_dir):
    view, controller = make()
    view.setGeometry(5, 40, 790, 500)  # the offscreen screen is 800x600
    controller.minimize()
    saved = QSettings(str(data_dir / "window.ini"), QSettings.Format.IniFormat)
    assert (data_dir / "window.ini").is_file() and saved.value("geometry")

    other, _ = make()  # make() resizes before showing, like app.run: the saved size must win
    assert wait_until(lambda: (other.width(), other.height()) == (790, 500), 2)
    assert (other.x(), other.y()) == (5, 40)


def test_maximized_state_is_remembered(make):
    view, controller = make()
    view.setGeometry(5, 40, 790, 500)
    controller.toggle_maximize()
    controller.minimize()
    other, again = make()
    assert wait_until(lambda: fills_screen(other), 2)
    again.toggle_maximize()
    assert other.geometry().getRect() == (5, 40, 790, 500)


def test_closing_to_the_tray_does_not_end_the_application(window):
    assert QApplication.quitOnLastWindowClosed() is False


def test_the_bridge_drives_a_real_controller(page, js):
    controller = page.bridges["windowApi"].controller
    assert isinstance(controller, WindowController)
    js("api.windowApi.minimize()")
    assert wait_until(lambda: not page.isVisible(), 5)
    controller.show_window()
    assert page.isVisible()


def on_screen(view):
    return view.screen().availableGeometry().contains(view.geometry())


def test_without_a_system_tray_the_window_is_only_minimized(window, monkeypatch):
    view, controller = window
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: False))
    controller.minimize()
    assert view.isVisible() and view.isMinimized()  # still reachable from the taskbar
    controller.show_window()
    assert not view.isMinimized()


def test_a_cancelled_shutdown_leaves_quit_and_close_working(window, sessions, quits, qtbot):
    view, controller = window
    controller.apply_settings({"onClose": "tray"})
    controller._session_ending()
    view.close()  # Windows closing the windows: must not be refused
    assert not view.isVisible() and sessions.killed is False and quits == []
    qtbot.wait(10)  # the shutdown was cancelled and the application goes on
    controller.show_window()
    view.close()
    assert not view.isVisible() and quits == []
    controller.quit()
    assert sessions.killed is True and quits == [True]


def test_quit_works_while_the_session_is_ending(window, quits):
    _, controller = window
    controller._session_ending()
    controller.quit()
    assert quits == [True]


def test_a_window_saved_on_a_monitor_that_is_gone_comes_back(make, data_dir):
    view, controller = make()
    controller.toggle_maximize()
    controller.minimize()
    saved = QSettings(str(data_dir / "window.ini"), QSettings.Format.IniFormat)
    saved.setValue("normal", QRect(3000, 2000, 790, 500))
    saved.sync()

    other, again = make()
    assert wait_until(lambda: fills_screen(other), 2)
    again.toggle_maximize()
    assert on_screen(other) and (other.width(), other.height()) == (790, 500)


def test_showing_an_unreachable_window_brings_it_back(window):
    view, controller = window
    view.setGeometry(5, 40, 790, 500)
    controller.minimize()
    view.move(3000, 2000)
    controller.show_window()
    assert on_screen(view)


@pytest.mark.parametrize("answers", [True, False])
def test_quit_waits_for_the_page_but_not_for_ever(window, sessions, quits, answers):
    view, controller = window
    asked = []
    controller.request_flush = lambda: asked.append(True)
    controller.quit()
    controller.quit()
    assert asked == [True] and not quits and not sessions.killed
    if answers:
        controller.flushed()
        assert quits == [True]
    assert wait_until(lambda: quits, 3)
    wait_until(lambda: False, 1.2)  # the timeout that is left over does nothing
    assert quits == [True] and sessions.killed and not view.isVisible()


def test_the_red_button_quits_unless_told_otherwise(window, quits):
    _, controller = window
    assert controller.on_close == "quit"
    controller.close()
    assert quits == [True]


def test_disposing_closes_nothing_and_quits_nothing(window, sessions, quits):
    view, controller = window
    controller.dispose()
    view.close()
    assert not view.isVisible() and quits == [] and not controller.tray.isVisible()


# --- rounded corners -----------------------------------------------------------------------


def test_the_window_can_be_seen_through(window):
    view, _ = window
    assert view.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)


@pytest.fixture
def states(window):
    told = []
    window[1].on_maximized = told.append
    return told


def test_the_page_is_told_when_the_window_is_maximized_and_restored(window, states):
    view, controller = window
    view.setGeometry(5, 40, 790, 500)
    states.clear()
    controller.toggle_maximize()
    assert states == [True]
    controller.toggle_maximize()
    assert states == [True, False]
    view.showMaximized()  # Win+Up
    assert wait_until(lambda: states[-1] is True, 2)
    view.showNormal()
    assert wait_until(lambda: states[-1] is False, 2)


def test_applying_the_settings_tells_the_state_again(window, states):
    view, controller = window
    controller.toggle_maximize()
    states.clear()
    WindowBridge(controller).applySettings("{}")
    assert states == [True]


def test_a_restored_maximized_window_is_told_to_the_page(make):
    view, controller = make()
    view.setGeometry(5, 40, 790, 500)
    controller.toggle_maximize()
    controller.minimize()
    other, again = make(show=False)
    told = []
    again.on_maximized = told.append
    other.show()
    assert wait_until(lambda: told and told[-1] is True, 2)


def test_the_page_has_a_transparent_background_and_hears_of_maximizing(page, js):
    assert page.page().backgroundColor().alpha() == 0
    js("window.told = []; window.setMaximized = on => window.told.push(on); 0")
    controller = page.bridges["windowApi"].controller
    controller.toggle_maximize()
    assert wait_until(lambda: js("window.told.at(-1)") is True, 5)
    controller.toggle_maximize()
    assert wait_until(lambda: js("window.told.at(-1)") is False, 5)
