"""Builds the Qt application and the web view that shows the interface."""

import sys

from PySide6.QtCore import QCoreApplication, QEvent, Qt, QUrl
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication

from bottega.paths import UI_DIR, default_data_dir


def prepare_environment() -> None:
    """Call before the QApplication exists."""
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)


def create_view(data_dir: str) -> QWebEngineView:
    view = QWebEngineView()
    # An unnamed profile is off the record: nothing is kept on disk.
    profile = QWebEngineProfile(QApplication.instance())
    page = QWebEnginePage(profile, view)
    page.destroyed.connect(profile.deleteLater)
    view.setPage(page)
    view.load(QUrl.fromLocalFile(str(UI_DIR / "index.html")))
    return view


def dispose_view(view: QWebEngineView) -> None:
    view.close()
    view.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)


def run() -> int:
    prepare_environment()
    qt = QApplication(sys.argv)
    qt.setApplicationName("Bottega")
    view = create_view(str(default_data_dir()))
    view.setWindowTitle("Bottega")
    view.resize(1100, 720)
    view.show()
    code = qt.exec()
    dispose_view(view)
    return code
