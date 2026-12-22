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


def _unless_cancelled(work, cancelled):
    """The result of ``work()``, or None as soon as ``cancelled`` is set.

    A blocked connection cannot be interrupted: it is left behind in a daemon thread, so that
    neither the pool nor quitting the application waits for it.
    """
    done, result = threading.Event(), []

    def run():
        try:
            result.append(work())
        finally:
            done.set()

    threading.Thread(target=run, daemon=True).start()
    while not done.wait(0.05):
        if cancelled.is_set():
            return None
    return result[0] if result else None


class HttpBridge(QObject):
    response = Signal(str, str)  # rid, JSON result
    portReady = Signal(str, bool)  # rid, ok

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pending = pending = {}  # rid -> Event that cancels it
        self.destroyed.connect(lambda: [event.set() for event in list(pending.values())])

    def _run(self, signal_name, rid, work):
        cancelled = self._pending[rid] = threading.Event()
        pending = self._pending

        def task():
            result = work(cancelled)
            pending.pop(rid, None)
            if result is None or cancelled.is_set():
                return
            try:
                getattr(self, signal_name).emit(rid, result)
            except RuntimeError:  # the window was closed in the meantime
                pass

        POOL.start(task)

    @Slot(str, str)
    def send(self, rid, json_request):
        request = json.loads(json_request)

        def work(cancelled):
            return _unless_cancelled(
                lambda: json.dumps(send(request, request.get("base", ""), cancelled=cancelled)), cancelled)

        self._run("response", rid, work)

    @Slot(str, int, int)
    def waitPort(self, rid, port, timeout_ms):
        self._run("portReady", rid, lambda cancelled: wait_port(port, timeout_ms / 1000, cancelled))

    @Slot(str)
    def cancel(self, rid):
        """Gives up a ``send`` or ``waitPort``: no signal is emitted for it."""
        if event := self._pending.get(rid):
            event.set()

    @Slot(str, result=str)
    def toCurl(self, json_request):
        request = json.loads(json_request)
        try:
            return to_curl(request, request.get("base", ""))
        except ValueError:
            return ""

    @Slot(str, result=str)
    def fromCurl(self, text):
        try:
            return json.dumps(from_curl(text))
        except ValueError:
            return ""


def create(context):
    return HttpBridge(context.view)
