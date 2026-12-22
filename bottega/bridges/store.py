"""``store`` on the channel. Placeholder until ``core/store.py`` exists: keeps data in memory."""

import json

from PySide6.QtCore import QObject, Slot


def _empty_data():
    settings = {"lang": "en", "theme": "dark", "shell": "PowerShell", "size": "13", "onClose": "tray"}
    return {"version": 1, "settings": settings, "projects": []}


class StoreBridge(QObject):
    def __init__(self, store=None, parent_window=None, parent=None):
        super().__init__(parent)
        self.store = store
        self.parent_window = parent_window
        self._data = _empty_data()

    @Slot(result=str)
    def load(self):
        return json.dumps({"data": self._data, "recovered": False})

    @Slot(str, result=str)
    def save(self, text):
        self._data = json.loads(text)
        return ""

    @Slot(result=str)
    def exportData(self):
        """``""`` on success, ``"cancelled"`` or ``"save_failed"``."""
        return "cancelled"

    @Slot(result=str)
    def importData(self):
        """``""`` on success, ``"cancelled"`` or ``"import_invalid"``."""
        return "cancelled"

    @Slot(str, result=str)
    def pickFolder(self, current):
        """Folder chosen in the system dialog, or ``""`` if cancelled."""
        return ""


def create(context):
    return StoreBridge(None, context.view, context.view)
