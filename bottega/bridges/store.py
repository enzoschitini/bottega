"""``store`` on the channel: the data file and the system file dialogs."""

import json
import os

from PySide6.QtCore import QObject, Slot
from PySide6.QtWidgets import QFileDialog

from bottega.core.store import Store

_FILTER = "JSON (*.json)"


class StoreBridge(QObject):
    def __init__(self, store: Store, parent_window=None, parent=None):
        super().__init__(parent)
        self.store = store
        self.parent_window = parent_window

    @Slot(result=str)
    def load(self):
        data, recovered = self.store.load()
        return json.dumps({"data": data, "recovered": recovered, "lost": self.store.lost})

    @Slot(str, result=str)
    def save(self, text):
        try:
            self.store.save(json.loads(text))
        except (OSError, ValueError, RecursionError):
            return "save_failed"
        return ""

    @Slot(result=str)
    def exportData(self):
        """``""`` on success, ``"cancelled"`` or ``"save_failed"``."""
        path, _ = QFileDialog.getSaveFileName(self.parent_window, "", "bottega-export.json", _FILTER)
        if not path:
            return "cancelled"
        try:
            self.store.export(path)
        except OSError:
            return "save_failed"
        return ""

    @Slot(result=str)
    def importData(self):
        """``""`` on success, ``"cancelled"``, ``"import_invalid"`` or ``"save_failed"``."""
        path, _ = QFileDialog.getOpenFileName(self.parent_window, "", "", _FILTER)
        if not path:
            return "cancelled"
        try:
            self.store.import_(path)
        except ValueError:
            return "import_invalid"
        except OSError:
            return "save_failed"
        return ""

    @Slot(str, result=str)
    def pickFolder(self, current):
        """Folder chosen in the system dialog, or ``""`` if cancelled."""
        start = current if os.path.isdir(current) else ""
        path = QFileDialog.getExistingDirectory(self.parent_window, "", start)
        return os.path.normpath(path) if path else ""


def create(context):
    return StoreBridge(Store(context.data_dir), context.view, context.view)
