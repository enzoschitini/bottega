"""Windows' own file and folder dialogs, called through ctypes.

Qt's ``QFileDialog`` keeps a history of its own in the registry; nothing is written by the
application here. Windows itself may still remember recently used folders, as it does for any
program that shows these dialogs.
"""

import contextlib
import ctypes
import sys
from ctypes import wintypes

OVERWRITE_PROMPT = 0x2
NO_CHANGE_DIR = 0x8
PICK_FOLDERS = 0x20
FORCE_FILESYSTEM = 0x40
PATH_MUST_EXIST = 0x800
FILE_MUST_EXIST = 0x1000
DONT_ADD_TO_RECENT = 0x02000000

_OPEN_CLASS = "{DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7}"
_SAVE_CLASS = "{C0B4E2F3-BA21-4773-8DBA-335EC946EB8B}"
_FILE_DIALOG = "{42F85136-DB7E-439C-85F1-E4075D135FC8}"
_SHELL_ITEM = "{43826D1E-E718-42EE-BC55-A1E261C37BFE}"
_CANCELLED = ctypes.c_long(0x800704C7).value
_FILESYSTEM_PATH = 0x80058000

# positions in the COM method tables
_RELEASE, _SHOW, _SET_FILE_TYPES, _SET_OPTIONS, _GET_OPTIONS = 2, 3, 4, 9, 10
_SET_FOLDER, _SET_FILE_NAME, _GET_RESULT, _SET_DEFAULT_EXTENSION = 12, 15, 20, 22
_GET_DISPLAY_NAME = 5

_ole32 = ctypes.WinDLL("ole32")
_shell32 = ctypes.WinDLL("shell32")
_ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]


class _Guid(ctypes.Structure):
    _fields_ = [("bytes", ctypes.c_byte * 16)]

    def __init__(self, text: str):
        super().__init__()
        _check(_ole32.CLSIDFromString(ctypes.c_wchar_p(text), ctypes.byref(self)))


class _FilterSpec(ctypes.Structure):
    _fields_ = [("name", wintypes.LPCWSTR), ("pattern", wintypes.LPCWSTR)]


def _check(result: int) -> None:
    if result < 0:
        raise OSError(f"Windows dialog error 0x{result & 0xFFFFFFFF:08X}")


class _Com:
    def __init__(self, pointer: ctypes.c_void_p):
        self.pointer = pointer

    def _call(self, index: int, types: tuple = (), *arguments) -> int:
        table = ctypes.cast(self.pointer, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        method = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *types)(table[index])
        return method(self.pointer, *arguments)

    def release(self) -> None:
        self._call(_RELEASE)


class _ShellItem(_Com):
    def path(self) -> str:
        text = ctypes.c_void_p()
        _check(self._call(_GET_DISPLAY_NAME, (wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p)),
                          _FILESYSTEM_PATH, ctypes.byref(text)))
        try:
            return ctypes.wstring_at(text)
        finally:
            _ole32.CoTaskMemFree(text)


class _Dialog(_Com):
    def options(self) -> int:
        found = wintypes.DWORD()
        _check(self._call(_GET_OPTIONS, (ctypes.POINTER(wintypes.DWORD),), ctypes.byref(found)))
        return found.value

    def add_options(self, options: int) -> None:
        _check(self._call(_SET_OPTIONS, (wintypes.DWORD,), self.options() | options))

    def json_files_only(self) -> None:
        specs = (_FilterSpec * 1)(_FilterSpec("JSON (*.json)", "*.json"))
        _check(self._call(_SET_FILE_TYPES, (wintypes.UINT, ctypes.POINTER(_FilterSpec)), 1, specs))
        _check(self._call(_SET_DEFAULT_EXTENSION, (wintypes.LPCWSTR,), "json"))

    def suggest_name(self, name: str) -> None:
        _check(self._call(_SET_FILE_NAME, (wintypes.LPCWSTR,), name))

    def start_in(self, folder: str) -> None:
        item = _shell_item(folder)
        try:
            _check(self._call(_SET_FOLDER, (ctypes.c_void_p,), item.pointer))
        finally:
            item.release()

    def result(self) -> str:
        pointer = ctypes.c_void_p()
        _check(self._call(_GET_RESULT, (ctypes.POINTER(ctypes.c_void_p),), ctypes.byref(pointer)))
        item = _ShellItem(pointer)
        try:
            return item.path()
        finally:
            item.release()


@contextlib.contextmanager
def _com():
    started = _ole32.CoInitializeEx(None, 0x2)  # apartment threaded, as dialogs need
    try:
        yield
    finally:
        if started >= 0:
            _ole32.CoUninitialize()


def _shell_item(path: str) -> _ShellItem:
    pointer = ctypes.c_void_p()
    _check(_shell32.SHCreateItemFromParsingName(
        ctypes.c_wchar_p(path), None, ctypes.byref(_Guid(_SHELL_ITEM)), ctypes.byref(pointer)))
    return _ShellItem(pointer)


def _show(dialog: _Dialog, owner: int) -> bool:
    """Show the dialog and wait; False if the user cancels. Tests replace this."""
    result = dialog._call(_SHOW, (wintypes.HWND,), owner or None)
    if result == _CANCELLED:
        return False
    _check(result)
    return True


def _run(kind: str, owner: int, options: int, setup=None) -> str:
    try:
        with _com():
            pointer = ctypes.c_void_p()
            _check(_ole32.CoCreateInstance(ctypes.byref(_Guid(kind)), None, 0x1,  # in this process
                                           ctypes.byref(_Guid(_FILE_DIALOG)), ctypes.byref(pointer)))
            dialog = _Dialog(pointer)
            try:
                dialog.add_options(options | DONT_ADD_TO_RECENT | NO_CHANGE_DIR | FORCE_FILESYSTEM)
                if setup:
                    setup(dialog)
                return dialog.result() if _show(dialog, owner) else ""
            finally:
                dialog.release()
    except OSError as error:
        print(f"Bottega: {error}", file=sys.stderr)
        return ""


def save_file(owner: int, name: str) -> str:
    """Where to write a JSON file, or ``""`` if cancelled."""
    def setup(dialog):
        dialog.json_files_only()
        dialog.suggest_name(name)

    return _run(_SAVE_CLASS, owner, OVERWRITE_PROMPT | PATH_MUST_EXIST, setup)


def open_file(owner: int) -> str:
    """A JSON file to read, or ``""`` if cancelled."""
    return _run(_OPEN_CLASS, owner, FILE_MUST_EXIST | PATH_MUST_EXIST, _Dialog.json_files_only)


def pick_folder(owner: int, start: str) -> str:
    """A folder, beginning at ``start`` if it is not empty, or ``""`` if cancelled."""
    def setup(dialog):
        if start:
            with contextlib.suppress(OSError):  # an unusual path: begin where Windows likes
                dialog.start_in(start)

    return _run(_OPEN_CLASS, owner, PICK_FOLDERS | PATH_MUST_EXIST, setup)
