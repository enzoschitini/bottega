"""``windowApi`` on the channel. Placeholder until ``window.py`` exists."""

from PySide6.QtCore import QObject, Slot


class WindowBridge(QObject):
    def __init__(self, controller=None, parent=None):
        super().__init__(parent)
        self.controller = controller  # a WindowController; without one every call is ignored

    def _call(self, name, *args):
        if self.controller is not None:
            getattr(self.controller, name)(*args)

    @Slot()
    def minimize(self):
        self._call("minimize")

    @Slot()
    def close(self):
        self._call("close")

    @Slot()
    def toggleMaximize(self):
        self._call("toggle_maximize")

    @Slot()
    def startDrag(self):
        self._call("start_drag")

    @Slot(str)
    def startResize(self, edge):
        self._call("start_resize", edge)

    @Slot(str)
    def applySettings(self, text):
        if self.controller is not None:
            import json

            self.controller.apply_settings(json.loads(text))

    @Slot()
    def quit(self):
        self._call("quit")


def create(context):
    # The window front builds the controller here. The sessions it needs (running_count,
    # kill_all) are context.bridges["terminal"].manager, which is None until the terminal exists.
    return WindowBridge(None, context.view)
