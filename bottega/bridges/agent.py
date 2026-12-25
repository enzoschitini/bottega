"""``agent`` on the channel: ``AgentManager``, with its events as a signal."""

import json
from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal, Slot

from bottega.core.agent import AgentError, AgentManager, find_files
from bottega.core.store import atomic_write


class AgentBridge(QObject):
    event = Signal(str, str)  # aid, JSON of the event
    _from_thread = Signal(str, str)

    def __init__(self, data_dir, manager=None, parent=None):
        super().__init__(parent)
        self.path = Path(data_dir) / "agents.json"  # the conversations, to show them again
        self._from_thread.connect(self.event, Qt.ConnectionType.QueuedConnection)
        # the app calls manager.kill_all() when closing
        self.manager = manager or AgentManager(self._push)

    def _push(self, aid: str, event: dict) -> None:
        self._from_thread.emit(aid, json.dumps(event))

    def _try(self, action, *args) -> str:
        try:
            action(*args)
        except AgentError as error:
            return error.code
        return ""

    @Slot(result=str)
    def load(self):
        try:
            text = self.path.read_text(encoding="utf-8")
            return text if isinstance(json.loads(text), list) else "[]"
        except (OSError, ValueError):
            return "[]"

    @Slot(str, result=str)
    def save(self, text):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write(self.path, text.encode("utf-8"))
        except OSError:
            return "save_failed"
        return ""

    @Slot(str, str, str, result=str)
    def start(self, aid, cwd, session):
        return self._try(self.manager.start, aid, cwd, session)

    @Slot(str, str, str, result=str)
    def send(self, aid, text, images):
        return self._try(self.manager.send, aid, text, json.loads(images))

    @Slot(str, str, result=str)
    def files(self, folder, query):
        return json.dumps(find_files(folder, query))

    @Slot(str, str, str, result=str)
    def configure(self, aid, key, value):
        return self._try(self.manager.configure, aid, key, value)

    @Slot(str, str, bool, result=str)
    def answer(self, aid, request, allow):
        return self._try(self.manager.answer, aid, request, allow)

    @Slot(str, result=str)
    def interrupt(self, aid):
        return self._try(self.manager.interrupt, aid)

    @Slot(str)
    def close(self, aid):
        self.manager.close(aid)


def create(context):
    return AgentBridge(context.data_dir, None, context.view)
