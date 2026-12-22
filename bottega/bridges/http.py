"""``http`` on the channel. Placeholder until ``core/http.py`` and ``core/curl.py`` exist."""

import json

from PySide6.QtCore import QObject, Signal, Slot


class HttpBridge(QObject):
    response = Signal(str, str)  # rid, JSON result
    portReady = Signal(str, bool)  # rid, ok

    @Slot(str, str)
    def send(self, rid, json_request):
        self.response.emit(rid, json.dumps({"error": "not implemented", "port": None}))

    @Slot(str, int, int)
    def waitPort(self, rid, port, timeout_ms):
        self.portReady.emit(rid, False)

    @Slot(str, result=str)
    def toCurl(self, json_request):
        return ""

    @Slot(str, result=str)
    def fromCurl(self, text):
        return ""


def create(context):
    return HttpBridge(context.view)
