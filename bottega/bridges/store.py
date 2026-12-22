"""``store`` on the channel: the data file and the system file dialogs."""

import json
import os

from PySide6.QtCore import QObject, Slot

from bottega import dialogs
from bottega.core.store import Store


class StoreBridge(QObject):
    def __init__(self, store: Store, parent_window=None, parent=None):
        super().__init__(parent)
        self.store = store
        self.parent_window = parent_window
        self.failed = False  # the last change could not be written: warn before quitting

    def _owner(self) -> int:
        return int(self.parent_window.winId()) if self.parent_window is not None else 0

    @Slot(result=str)
    def load(self):
        data, recovered = self.store.load()
        return json.dumps({"data": data, "recovered": recovered, "lost": self.store.lost})

    @Slot(str, result=str)
    def save(self, text):
        try:
            self.store.save(json.loads(text))
        except (OSError, ValueError, RecursionError):
            self.failed = True
            return "save_failed"
        self.failed = False
        return ""

    @Slot(result=str)
    def exportData(self):
        """``""`` on success, ``"cancelled"`` or ``"save_failed"``."""
        path = dialogs.save_file(self._owner(), "bottega-export.json")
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
        path = dialogs.open_file(self._owner())
        if not path:
            return "cancelled"
        try:
            self.store.import_(path)
        except ValueError:
            return "import_invalid"
        except OSError:
            return "save_failed"
        self.failed = False
        return ""

    @Slot(str, result=str)
    def pickFolder(self, current):
        """Folder chosen in the system dialog, or ``""`` if cancelled."""
        start = current if os.path.isdir(current) else ""
        path = dialogs.pick_folder(self._owner(), start)
        return os.path.normpath(path) if path else ""


def create(context):
    return StoreBridge(Store(context.data_dir), context.view, context.view)
