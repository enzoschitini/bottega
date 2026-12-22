"""``terminal`` on the channel: the slots of ``TerminalManager`` and its callbacks as signals.

The manager calls back from its reader threads. Output is collected here and emitted from the
interface thread at most every ``BATCH_MS``, so a chatty program cannot flood the page.
"""

import json
import threading

from PySide6.QtCore import QObject, Qt, QTimer, Signal, Slot

from bottega.core import ports
from bottega.core.terminal import TerminalError, TerminalManager

BATCH_MS = 15


class TerminalBridge(QObject):
    output = Signal(str, str)  # sid, data
    exited = Signal(str, int)  # sid, exit code
    _waiting_data = Signal()  # from any thread: there is something to flush

    def __init__(self, manager=None, parent=None):
        super().__init__(parent)
        self._lock = threading.Lock()
        self._chunks: dict[str, list[str]] = {}
        self._codes: list[tuple[str, int]] = []
        self._scheduled = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(BATCH_MS)
        self._timer.timeout.connect(self._flush)
        self._waiting_data.connect(self._timer.start, Qt.ConnectionType.QueuedConnection)
        # the app calls manager.kill_all() when closing
        self.manager = manager or TerminalManager(self.push_output, self.push_exit)

    def push_output(self, sid: str, data: str) -> None:
        with self._lock:
            self._chunks.setdefault(sid, []).append(data)
        self._schedule()

    def push_exit(self, sid: str, code: int) -> None:
        with self._lock:
            self._codes.append((sid, code))
        self._schedule()

    def _schedule(self) -> None:
        with self._lock:
            if self._scheduled:
                return
            self._scheduled = True
        self._waiting_data.emit()

    def _flush(self) -> None:
        with self._lock:
            chunks, self._chunks = self._chunks, {}
            codes, self._codes = self._codes, []
            self._scheduled = False
        for sid, parts in chunks.items():
            self.output.emit(sid, "".join(parts))
        for sid, code in codes:  # after the output: it was all queued before the exit
            self.exited.emit(sid, code)

    @Slot(str, str, str, str, int, int, result=str)
    def start(self, sid, shell, cwd, command, cols, rows):
        try:
            self.manager.start(sid, shell, cwd, command, cols, rows)
        except TerminalError as error:
            return error.code
        return ""

    @Slot(str, str)
    def write(self, sid, data):
        self.manager.write(sid, data)

    @Slot(str, int, int)
    def resize(self, sid, cols, rows):
        self.manager.resize(sid, cols, rows)

    @Slot(str)
    def kill(self, sid):
        self.manager.kill(sid)

    @Slot(int, result=str)
    def portHolder(self, port):
        """``{pid, name, sid}`` of who listens on the port (``sid``: a session of ours), or ``""``."""
        found = ports.listener(port)
        if found is None:
            return ""
        pid, name = found
        return json.dumps({"pid": pid, "name": name, "sid": self.manager.owner_of(pid)})

    @Slot(result=str)
    def stats(self):
        return json.dumps(self.manager.stats())

    @Slot(result=str)
    def shells(self):
        return json.dumps(self.manager.available_shells())


def create(context):
    return TerminalBridge(None, context.view)
