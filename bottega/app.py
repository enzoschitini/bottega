"""Builds the Qt application and the web view that shows the interface."""

import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, Qt, QUrl
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication

from bottega.bridges import Context, http, store, terminal, window
from bottega.paths import UI_DIR, default_data_dir
from bottega.web import locked_down_view


def prepare_environment() -> None:
    """Call before the QApplication exists."""
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    # Otherwise Qt writes a shader cache under %LOCALAPPDATA%, outside the data folder.
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_DisableShaderDiskCache)


# Name on the channel -> module with the factory. Order matters: see bottega.bridges.
BRIDGES = {"terminal": terminal, "store": store, "http": http, "windowApi": window}


def create_view(data_dir: str) -> QWebEngineView:
    """The view with the interface and the bridges, available as ``view.bridges``."""
    view = locked_down_view()
    context = Context(Path(data_dir), view)
    channel = QWebChannel(view.page())
    for name, module in BRIDGES.items():
        context.bridges[name] = module.create(context)
        channel.registerObject(name, context.bridges[name])
    view.page().setWebChannel(channel)
    view.bridges = context.bridges
    view.load(QUrl.fromLocalFile(str(UI_DIR / "index.html")))
    return view


def dispose_view(view: QWebEngineView) -> None:
    manager = view.bridges["terminal"].manager
    if manager is not None:
        manager.kill_all()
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
