"""``http`` on the channel: requests and port waits run in a thread pool, curl is immediate."""

import json
import threading

from PySide6.QtCore import QObject, QThreadPool, Signal, Slot

from bottega.core.curl import from_curl, to_curl
from bottega.core.http import send, wait_port


# Shared and never destroyed with a window: a pool must not be torn down by one of its own threads.
# Separate from the global pool, so that waiting for ports does not hold back other work.
POOL = QThreadPool()
POOL.setMaxThreadCount(16)


class HttpBridge(QObject):
    response = Signal(str, str)  # rid, JSON result
    portReady = Signal(str, bool)  # rid, ok

    def __init__(self, parent=None):
        super().__init__(parent)
        self._closing = closing = threading.Event()
        self.destroyed.connect(lambda: closing.set())  # ends the pending port waits

    def _run(self, signal_name, rid, work):
        def task():
            result = work()
            try:
                getattr(self, signal_name).emit(rid, result)
            except RuntimeError:  # the window was closed in the meantime
                pass

        POOL.start(task)

    @Slot(str, str)
    def send(self, rid, json_request):
        request = json.loads(json_request)
        self._run("response", rid, lambda: json.dumps(send(request, request.get("base", ""))))

    @Slot(str, int, int)
    def waitPort(self, rid, port, timeout_ms):
        closing = self._closing
        self._run("portReady", rid, lambda: wait_port(port, timeout_ms / 1000, closing))

    @Slot(str, result=str)
    def toCurl(self, json_request):
        request = json.loads(json_request)
        return to_curl(request, request.get("base", ""))

    @Slot(str, result=str)
    def fromCurl(self, text):
        try:
            return json.dumps(from_curl(text))
        except ValueError:
            return ""


def create(context):
    return HttpBridge(context.view)
