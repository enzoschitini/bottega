"""The frameless main window: its buttons, the tray icon and the single instance.

Nothing here touches the system: the window placement goes to ``window.ini`` in the data folder
(QSettings would otherwise write to the registry) and there is no automatic start.
"""

import ctypes
import hashlib
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from PySide6.QtCore import QEvent, QLockFile, QObject, QPoint, QRect, QSettings, Qt, QTimer
from PySide6.QtGui import QCursor, QGuiApplication, QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon, QWidget

from bottega.paths import UI_DIR, default_data_dir

# The interface hides the three window buttons below 760 px.
MIN_WIDTH, MIN_HEIGHT = 780, 480
DEFAULT_SIZE = (1100, 720)
# quitting waits this long, at most, for the page to write what it has not saved yet
FLUSH_TIMEOUT_MS = 1000

# [english, italian, portuguese], the same order as ui/js/i18n.js
TEXTS = {
    "open": ("Open", "Apri", "Abrir"),
    "quit": ("Quit and stop all", "Esci e ferma tutto", "Sair e encerrar tudo"),
    "none": ("No commands running.", "Nessun comando in esecuzione.", "Nenhum comando rodando."),
    "one": ("1 command is still running.", "1 comando è ancora in esecuzione.",
            "1 comando continua rodando."),
    "many": ("{n} commands are still running.", "{n} comandi sono ancora in esecuzione.",
             "{n} comandos continuam rodando."),
    "unsaved": ("Your last changes could not be saved. Quit anyway and lose them?",
                "Impossibile salvare le ultime modifiche. Uscire comunque e perderle?",
                "Não foi possível salvar as últimas alterações. Sair mesmo assim e perdê-las?"),
}
LANGS = ("en", "it", "pt")

_TOP, _BOTTOM = Qt.Edge.TopEdge, Qt.Edge.BottomEdge
_LEFT, _RIGHT = Qt.Edge.LeftEdge, Qt.Edge.RightEdge
EDGES = {
    "top": _TOP, "bottom": _BOTTOM, "left": _LEFT, "right": _RIGHT,
    "top-left": _TOP | _LEFT, "top-right": _TOP | _RIGHT,
    "bottom-left": _BOTTOM | _LEFT, "bottom-right": _BOTTOM | _RIGHT,
}


class Sessions(Protocol):
    def running_count(self) -> int: ...
    def kill_all(self) -> None: ...


def _reachable(rect: QRect) -> QRect:
    """``rect`` if its window buttons are on some screen; else centred on the main one."""
    buttons = rect.topLeft() + QPoint(40, 20)
    if any(s.availableGeometry().contains(buttons) for s in QGuiApplication.screens()):
        return rect
    area = QGuiApplication.primaryScreen().availableGeometry()
    result = QRect(QPoint(), rect.size().boundedTo(area.size()))
    result.moveCenter(area.center())
    return result


class WindowController(QObject):
    def __init__(
        self,
        view: QWidget,
        sessions: Sessions | None,
        *,
        data_dir: Path | None = None,
        quit_app: Callable[[], None] | None = None,
    ):
        super().__init__(view)
        self.view = view
        self.sessions = sessions
        self.on_close = "quit"
        self.lang = "en"
        self._quit_app = QApplication.quit if quit_app is None else quit_app
        self._quitting = False
        self._finished = False
        # asks the page to save; it answers by calling flushed()
        self.request_flush: Callable[[], None] | None = None
        self.save_failed: Callable[[], bool] = lambda: False
        self._asking = False
        # tells the page, which drops the rounded corners of a maximized window
        self.on_maximized: Callable[[bool], None] | None = None
        self._told_maximized = False
        self._deadline = QTimer(self, singleShot=True)
        self._deadline.timeout.connect(self._finish_quit)
        self._session_closing = False  # Windows is closing the windows to log off
        self._restored = False
        self._normal: QRect | None = None  # geometry before the last maximize
        ini = Path(data_dir or default_data_dir()) / "window.ini"
        self._placement = QSettings(str(ini), QSettings.Format.IniFormat)

        view.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowMinMaxButtonsHint
        )
        # The corners the page rounds are see-through. Only takes effect before the first show.
        view.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        view.setMinimumSize(MIN_WIDTH, MIN_HEIGHT)
        view.resize(*DEFAULT_SIZE)
        icon = QIcon(str(UI_DIR / "logo.ico"))
        view.setWindowIcon(icon)
        view.installEventFilter(self)

        # The application lives in the tray: hiding the window must not end it.
        QApplication.setQuitOnLastWindowClosed(False)
        # Windows logging off closes every window; refusing would hold the shutdown.
        QGuiApplication.instance().commitDataRequest.connect(self._session_ending)

        self.tray = QSystemTrayIcon(icon, self)
        menu = QMenu(view)
        self._open_action = menu.addAction("", self.show_window)
        self._quit_action = menu.addAction("", self.quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.messageClicked.connect(self.show_window)
        self._retranslate()
        self.tray.show()

        self._timer = QTimer(self, interval=1000)
        self._timer.timeout.connect(self.refresh_tooltip)
        self._timer.start()

    # --- the three buttons, dragging and resizing ---

    def minimize(self) -> None:
        """Yellow button: always to the tray (to the taskbar if there is none)."""
        self._save_placement()
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.view.hide()
        else:
            self.view.showMinimized()
        self.refresh_tooltip()

    def close(self) -> None:
        """Red button and Alt+F4: follow the ``onClose`` setting."""
        if self.on_close == "quit":
            self.quit()
        else:
            self.minimize()

    def toggle_maximize(self) -> None:
        """Green button. Done with plain geometry: on a frameless window, ``showMaximized``
        was seen to lose its state, leaving no way back."""
        if self.view.isMaximized():  # maximized by Windows itself (Win+Up)
            self.view.showNormal()
        elif self._is_maximized():
            self.view.setGeometry(_reachable(self._normal))
        else:
            self._maximize(self.view.geometry())

    def _maximize(self, normal: QRect) -> None:
        self._normal = normal
        self.view.setGeometry(self.view.screen().availableGeometry())  # leaves the taskbar free

    def _is_maximized(self) -> bool:
        return self.view.isMaximized() or (
            self._normal is not None
            and self.view.geometry() == self.view.screen().availableGeometry()
        )

    def start_drag(self) -> None:
        if self._is_maximized():
            self._restore_under_cursor()
        handle = self.view.windowHandle()
        if handle is not None:
            handle.startSystemMove()

    def start_resize(self, edge: str) -> None:
        handle = self.view.windowHandle()
        if handle is not None and edge in EDGES and not self._is_maximized():
            handle.startSystemResize(EDGES[edge])

    def notify_maximized(self, *, again: bool = False) -> None:
        """Call ``on_maximized`` if the state changed, or regardless with ``again``."""
        maximized = self._is_maximized()
        if again or maximized != self._told_maximized:
            self._told_maximized = maximized
            if self.on_maximized is not None:
                self.on_maximized(maximized)

    def _restore_under_cursor(self) -> None:
        """Keep the top bar under the mouse when a maximized window is dragged."""
        cursor = QCursor.pos()
        ratio = (cursor.x() - self.view.x()) / max(1, self.view.width())
        offset_y = cursor.y() - self.view.y()
        self.toggle_maximize()
        width = self.view.width()
        self.view.move(cursor - QPoint(int(width * min(max(ratio, 0), 1)), max(offset_y, 0)))

    # --- showing and quitting ---

    def show_window(self) -> None:
        state = self.view.windowState() & ~Qt.WindowState.WindowMinimized
        self.view.setWindowState(state | Qt.WindowState.WindowActive)
        self.view.show()
        geometry = self.view.geometry()
        if _reachable(geometry) != geometry:
            self.view.setGeometry(_reachable(geometry))
        self.view.raise_()
        self.view.activateWindow()

    def quit(self) -> None:
        if self._quitting:
            return
        self._quitting = True
        if self.request_flush is None:
            self._finish_quit()
            return
        self._deadline.start(FLUSH_TIMEOUT_MS)
        self.request_flush()

    def flushed(self) -> None:
        if self._quitting:
            self._finish_quit()

    def confirm_unsaved(self) -> bool:
        """True if the user accepts to quit and lose what could not be saved."""
        buttons = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        box = QMessageBox(QMessageBox.Icon.Warning, "Bottega", self._text("unsaved"), buttons, self.view)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        return box.exec() == QMessageBox.StandardButton.Yes

    def _finish_quit(self) -> None:
        if self._finished or self._asking:
            return
        self._deadline.stop()
        if self.save_failed():
            self._asking = True  # the dialog runs events: the page may answer meanwhile
            try:
                leave = self.confirm_unsaved()
            finally:
                self._asking = False
            if not leave:
                self._quitting = False
                self.show_window()
                return
        self._finished = True
        if self.sessions is not None:
            self.sessions.kill_all()
        self.dispose()
        self.view.close()
        self._quit_app()

    def dispose(self) -> None:
        """Stop watching the view, so that closing it from here on is just closing it."""
        self._deadline.stop()
        self._timer.stop()
        self.tray.hide()
        self._save_placement()
        self.view.removeEventFilter(self)

    def watch_instance(self, server: QLocalServer) -> None:
        """Come to the front whenever another instance knocks on ``server``."""
        def answer():
            while server.hasPendingConnections():
                socket = server.nextPendingConnection()
                socket.disconnected.connect(socket.deleteLater)
                socket.disconnectFromServer()
                self.show_window()

        server.newConnection.connect(answer)
        answer()  # one may have arrived while the application was starting

    # --- settings and tray ---

    def notify(self, title: str, body: str) -> None:
        """A Windows notification; clicking it brings the window back."""
        if self.tray.isVisible():
            self.tray.showMessage(title, body[:200], self.tray.icon(), 6000)

    def apply_settings(self, settings: dict) -> None:
        self.on_close = settings.get("onClose", self.on_close)
        self.lang = settings.get("lang", self.lang)
        self._retranslate()

    def _text(self, key: str) -> str:
        return TEXTS[key][LANGS.index(self.lang) if self.lang in LANGS else 0]

    def _retranslate(self) -> None:
        self._open_action.setText(self._text("open"))
        self._quit_action.setText(self._text("quit"))
        self.refresh_tooltip()

    def refresh_tooltip(self) -> None:
        n = self.sessions.running_count() if self.sessions is not None else 0
        key = "none" if n == 0 else "one" if n == 1 else "many"
        text = "Bottega\n" + self._text(key).format(n=n)
        if text != self.tray.toolTip():
            self.tray.setToolTip(text)

    def _tray_activated(self, reason) -> None:
        reasons = QSystemTrayIcon.ActivationReason
        if reason in (reasons.Trigger, reasons.DoubleClick):
            self.show_window()

    # --- window events ---

    def _save_placement(self) -> None:
        # Never before the first show: that would overwrite the saved place with the default.
        if self._restored:
            self._placement.setValue("geometry", self.view.saveGeometry())
            maximized = self._is_maximized() and self._normal is not None
            self._placement.setValue("normal", self._normal if maximized else QRect())
            self._placement.sync()

    def _session_ending(self, *_) -> None:
        self._save_placement()
        self._session_closing = True
        # The windows are closed before the event loop runs again; if the shutdown
        # is cancelled the application must behave as before.
        QTimer.singleShot(0, self, self._session_goes_on)

    def _session_goes_on(self) -> None:
        self._session_closing = False

    def eventFilter(self, watched, event) -> bool:
        kind = event.type()
        if kind == QEvent.Type.Close and not (self._quitting or self._session_closing):
            self.close()
            if not self._finished:  # it went to the tray, or the page is still saving
                event.ignore()
                return True
            event.accept()  # quit() cannot close a window that is already closing
        if kind == QEvent.Type.Show and not self._restored:
            # Here and not in __init__: whatever size the caller set before show() is replaced.
            self._restored = True
            geometry = self._placement.value("geometry")
            if geometry is not None:
                self.view.restoreGeometry(geometry)
                normal = self._placement.value("normal")
                if isinstance(normal, QRect) and normal.isValid():
                    self._maximize(_reachable(normal))
        if kind in (QEvent.Type.Resize, QEvent.Type.Move, QEvent.Type.WindowStateChange):
            self.notify_maximized()
        return False


def single_instance(
    name: str = "Bottega-single", *, data_dir: Path | None = None
) -> QLocalServer | None:
    """The server that marks this instance, or ``None`` after waking the one already running.

    One instance per data folder: copies of the portable app do not block each other. Keep a
    reference to the returned server, which holds the lock.
    """
    folder = Path(data_dir or default_data_dir()).resolve()
    key = hashlib.sha256(str(folder).lower().encode()).hexdigest()[:16]
    name = f"{name}-{key}"

    # Windows lets two servers listen on the same pipe, so the lock file is what decides.
    lock = None
    try:
        folder.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(folder / "bottega.lock"))
        lock.setStaleLockTime(0)  # stale only if its process is gone, however old
        if not lock.tryLock(0) and lock.error() == QLockFile.LockError.LockFailedError:
            _wake(name)
            return None
    except OSError as error:
        print(f"Bottega: no single instance lock: {error}", file=sys.stderr)

    server = QLocalServer()
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    if not server.listen(name):
        print(f"Bottega: single instance cannot be woken: {server.errorString()}", file=sys.stderr)
    server.lock = lock  # released when the server is discarded
    return server


def _wake(name: str) -> None:
    socket = QLocalSocket()
    socket.connectToServer(name)
    if socket.waitForConnected(1000):
        if sys.platform == "win32":
            # The new process may take the foreground; pass that right to the running one.
            ctypes.windll.user32.AllowSetForegroundWindow(-1)
        socket.disconnectFromServer()
