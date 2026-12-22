"""The locked-down web view: only the application's own files can be loaded."""

from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtWebEngineCore import (
    QWebEnginePage,
    QWebEngineProfile,
    QWebEngineSettings,
    QWebEngineUrlRequestInterceptor,
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication

from bottega.paths import UI_DIR


def is_own_file(url: QUrl) -> bool:
    # A non-empty host is a network share: rejected before touching the path.
    if url.scheme() != "file" or url.host():
        return False
    return Path(url.toLocalFile()).resolve().is_relative_to(UI_DIR)


class _Interceptor(QWebEngineUrlRequestInterceptor):
    def interceptRequest(self, info):
        url = info.requestUrl()
        if url.scheme() not in ("qrc", "data") and not is_own_file(url):
            info.block(True)


class Page(QWebEnginePage):
    def __init__(self, profile, parent):
        super().__init__(profile, parent)
        self.console: list[str] = []  # read by the tests

    def acceptNavigationRequest(self, url, navigation_type, is_main_frame):
        return is_own_file(url)

    def createWindow(self, window_type):
        return None

    def javaScriptConfirm(self, origin, message):
        from PySide6.QtWidgets import QMessageBox

        answer = QMessageBox.question(self.parent(), "Bottega", message)
        return answer == QMessageBox.StandardButton.Yes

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
    # The default menu offers "Reload", which would throw the open sessions away.
    view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
    return view
