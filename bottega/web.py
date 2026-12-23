"""The locked-down web view: only the application's own files can be loaded.

The interface is served as ``app://ui/...`` by a handler that reads nothing outside ``UI_DIR``.
It is not loaded from ``file:``, which Qt cannot intercept: any file of the computer could be
named there.
"""

from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, Qt, QUrl
from PySide6.QtWebEngineCore import (
    QWebEnginePage,
    QWebEngineProfile,
    QWebEngineSettings,
    QWebEngineUrlRequestInterceptor,
    QWebEngineUrlRequestJob,
    QWebEngineUrlScheme,
    QWebEngineUrlSchemeHandler,
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QMessageBox

from bottega.paths import UI_DIR


SCHEME = b"app"
HOST = "ui"
START_URL = QUrl(f"app://{HOST}/index.html")
_TYPES = {
    ".html": b"text/html",
    ".js": b"text/javascript",
    ".css": b"text/css",
    ".svg": b"image/svg+xml",
}


def register_scheme() -> None:
    """Call before the QApplication exists."""
    if not QWebEngineUrlScheme.schemeByName(SCHEME).name().isEmpty():
        return
    scheme = QWebEngineUrlScheme(SCHEME)
    scheme.setSyntax(QWebEngineUrlScheme.Syntax.Host)
    # Secure: crypto.randomUUID and the clipboard need it.
    scheme.setFlags(QWebEngineUrlScheme.Flag.SecureScheme)
    QWebEngineUrlScheme.registerScheme(scheme)


def ui_file(url: QUrl) -> Path | None:
    """The file of the interface that ``url`` names, or None."""
    if url.scheme() != SCHEME.decode() or url.host() != HOST:
        return None
    relative = url.path().lstrip("/")
    # A drive or a network share is refused before the file system is asked about it.
    if ":" in relative or "\\" in relative:
        return None
    path = (UI_DIR / relative).resolve()
    return path if path.is_relative_to(UI_DIR) and path.suffix in _TYPES and path.is_file() else None


class _UiHandler(QWebEngineUrlSchemeHandler):
    def requestStarted(self, job):
        path = ui_file(job.requestUrl())
        if path is None or bytes(job.requestMethod()) != b"GET":
            job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)
            return
        body = QBuffer(job)  # lives as long as the request
        body.setData(path.read_bytes())
        body.open(QIODevice.OpenModeFlag.ReadOnly)
        job.reply(_TYPES[path.suffix], body)


class _Interceptor(QWebEngineUrlRequestInterceptor):
    def interceptRequest(self, info):
        url = info.requestUrl()
        own = url.scheme() == SCHEME.decode() and url.host() == HOST
        if not own and url.scheme() != "data":
            info.block(True)


class Page(QWebEnginePage):
    def __init__(self, profile, parent):
        super().__init__(profile, parent)
        self.console: list[str] = []  # read by the tests

    def acceptNavigationRequest(self, url, navigation_type, is_main_frame):
        return ui_file(url) is not None

    def createWindow(self, window_type):
        return None

    def javaScriptConfirm(self, origin, message):
        buttons = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        box = QMessageBox(QMessageBox.Icon.Question, "Bottega", "", buttons, self.parent())
        box.setTextFormat(Qt.TextFormat.PlainText)  # names from imported data are not markup
        box.setText(message)
        return box.exec() == QMessageBox.StandardButton.Yes

    def javaScriptConsoleMessage(self, level, message, line, source):
        self.console.append(f"{level.name} {Path(source).name}:{line} {message}")
        if level != QWebEnginePage.JavaScriptConsoleMessageLevel.InfoMessageLevel:
            print(f"[js] {self.console[-1]}")


def locked_down_view() -> QWebEngineView:
    view = QWebEngineView()
    # An unnamed profile is off the record: nothing is kept on disk.
    profile = QWebEngineProfile(QApplication.instance())
    interceptor = _Interceptor(profile)
    profile.setUrlRequestInterceptor(interceptor)
    handler = _UiHandler(profile)
    profile.installUrlSchemeHandler(SCHEME, handler)

    page = Page(profile, view)
    page.destroyed.connect(profile.deleteLater)
    settings = page.settings()
    attribute = QWebEngineSettings.WebAttribute
    settings.setAttribute(attribute.LocalContentCanAccessRemoteUrls, False)
    settings.setAttribute(attribute.JavascriptCanOpenWindows, False)
    settings.setAttribute(attribute.PluginsEnabled, False)
    settings.setAttribute(attribute.PdfViewerEnabled, False)
    # Needed to copy from the terminal and the cURL panel.
    settings.setAttribute(attribute.JavascriptCanAccessClipboard, True)
    view.setPage(page)
    page.setBackgroundColor(Qt.GlobalColor.transparent)  # the page draws its rounded window
    # PySide drops the Python methods of an object nothing refers to: the interceptor was never
    # called while it was only the child of its profile.
    view.web_parts = (interceptor, handler)
    # The default menu offers "Reload", which would throw the open sessions away.
    view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
    return view
