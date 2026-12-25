"""``windowApi`` on the channel: the interface's way to the WindowController."""

import json

from PySide6.QtCore import QObject, Slot

from bottega.window import WindowController


class WindowBridge(QObject):
    def __init__(self, controller: WindowController, parent=None):
        super().__init__(parent)
        self.controller = controller

    @Slot()
    def minimize(self):
        self.controller.minimize()

    @Slot()
    def close(self):
        self.controller.close()

    @Slot()
    def toggleMaximize(self):
        self.controller.toggle_maximize()

    @Slot()
    def startDrag(self):
        self.controller.start_drag()

    @Slot(str)
    def startResize(self, edge):
        self.controller.start_resize(edge)

    @Slot(str)
    def applySettings(self, text):
        self.controller.apply_settings(json.loads(text))
        # sent when the page starts: a window restored as maximized was not announced to it yet
        self.controller.notify_maximized(again=True)

    @Slot()
    def quit(self):
        self.controller.quit()

    @Slot(str, str)
    def notify(self, title, body):
        self.controller.notify(title, body)

    @Slot()
    def flushed(self):
        """The page has written its pending changes."""
        self.controller.flushed()


class _Running:
    """Terminals and agents as one: both are counted in the tray and ended on quitting."""

    def __init__(self, managers):
        self.managers = managers

    def running_count(self) -> int:
        return sum(manager.running_count() for manager in self.managers)

    def kill_all(self) -> None:
        for manager in self.managers:
            manager.kill_all()


def create(context):
    managers = [context.bridges[name].manager for name in ("terminal", "agent") if name in context.bridges]
    sessions = _Running(managers) if managers else None
    controller = WindowController(context.view, sessions, data_dir=context.data_dir)
    store = context.bridges.get("store")
    if store is not None:
        controller.save_failed = lambda: store.failed
    if hasattr(context.view, "page"):
        controller.request_flush = lambda: context.view.page().runJavaScript("flushBeforeQuit()")
        controller.on_maximized = lambda on: context.view.page().runJavaScript(
            f"window.setMaximized && setMaximized({'true' if on else 'false'})")
    return WindowBridge(controller, context.view)
