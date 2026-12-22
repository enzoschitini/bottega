"""``terminal`` on the channel. Placeholder until ``core/terminal.py`` exists."""

import json

from PySide6.QtCore import QObject, Signal, Slot


class TerminalBridge(QObject):
    output = Signal(str, str)  # sid, data
    exited = Signal(str, int)  # sid, exit code

    def __init__(self, manager=None, parent=None):
        super().__init__(parent)
        self.manager = manager  # a TerminalManager; the app calls kill_all() on it when closing

    @Slot(str, str, str, str, int, int, result=str)
    def start(self, sid, shell, cwd, command, cols, rows):
        return "start_failed"

    @Slot(str, str)
    def write(self, sid, data):
        pass

    @Slot(str, int, int)
    def resize(self, sid, cols, rows):
        pass

    @Slot(str)
    def kill(self, sid):
        pass

    @Slot(result=str)
    def shells(self):
        return json.dumps(["PowerShell", "CMD", "Git Bash"])


def create(context):
    return TerminalBridge(None, context.view)
