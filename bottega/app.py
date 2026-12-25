"""Builds the Qt application and the web view that shows the interface."""

import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication

from bottega.bridges import Context, agent, http, project, store, system, terminal, window
from bottega.paths import default_data_dir
from bottega.web import START_URL, locked_down_view, register_scheme
from bottega.window import single_instance


def prepare_environment() -> None:
    """Call before the QApplication exists."""
    register_scheme()
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    # Otherwise Qt writes a shader cache under %LOCALAPPDATA%, outside the data folder.
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_DisableShaderDiskCache)


# Name on the channel -> module with the factory. Order matters: see bottega.bridges.
BRIDGES = {"terminal": terminal, "store": store, "http": http, "project": project, "agent": agent, "windowApi": window, "system": system}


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
    view.load(START_URL)
    return view


def dispose_view(view: QWebEngineView) -> None:
    manager = view.bridges["terminal"].manager
    if manager is not None:
        manager.kill_all()
    view.bridges["agent"].manager.kill_all()
    view.bridges["system"].release()
    view.bridges["windowApi"].controller.dispose()  # closing is not the user's red button
    view.close()
    if instance := getattr(view, "instance", None):
        instance.close()
        if instance.lock is not None:
            instance.lock.unlock()
    view.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)


def start(data_dir: Path) -> QWebEngineView | None:
    """Open the window, or return ``None`` after waking the one already open on this folder."""
    instance = single_instance(data_dir=data_dir)
    if instance is None:
        return None
    view = create_view(str(data_dir))
    view.instance = instance  # holds the lock for as long as the window exists
    view.bridges["windowApi"].controller.watch_instance(instance)
    view.setWindowTitle("Bottega")
    view.show()
    return view


def run() -> int:
    prepare_environment()
    qt = QApplication(sys.argv)
    qt.setApplicationName("Bottega")
    view = start(default_data_dir())
    if view is None:
        return 0
    code = qt.exec()
    dispose_view(view)
    return code
