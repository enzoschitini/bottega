"""Bottega-Setup.exe and uninstall.exe: the same file, built twice.

With ``payload.zip`` inside it installs; without it, it uninstalls. Everything belongs to the current
user (no administrator): the application folder, one Start menu shortcut and one entry in "Installed
apps". The ``data`` folder is never removed. Standard library only.
"""

import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from ctypes import wintypes
from pathlib import Path, PurePosixPath

MANIFEST = "install.json"  # the files the installer wrote, the only ones it may remove
REGISTRY_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Bottega"

# [English, Italian, Portuguese]
TEXT = {
    "ask_install": ["Install Bottega for your user?", "Installare Bottega per il tuo utente?",
                    "Instalar o Bottega para o seu usuário?"],
    "installed": ["Bottega was installed. It is in the Start menu.", "Bottega è stato installato. È nel menu Start.",
                  "O Bottega foi instalado. Ele está no menu Iniciar."],
    "ask_uninstall": ["Uninstall Bottega? Your projects and commands are kept.",
                      "Disinstallare Bottega? Progetti e comandi vengono conservati.",
                      "Desinstalar o Bottega? Os seus projetos e comandos são mantidos."],
    "uninstalled": ["Bottega was removed. Your data is still in:", "Bottega è stato rimosso. I tuoi dati sono in:",
                    "O Bottega foi removido. Os seus dados continuam em:"],
    "removed": ["Bottega was removed.", "Bottega è stato rimosso.", "O Bottega foi removido."],
    "running": ["Bottega is open. Quit it from the icon near the clock and try again.",
                "Bottega è aperto. Chiudilo dall'icona vicino all'orologio e riprova.",
                "O Bottega está aberto. Saia pelo ícone perto do relógio e tente de novo."],
    "admin": ["Do not run this as administrator.", "Non eseguire come amministratore.",
              "Não execute como administrador."],
    "failed": ["It did not work:", "Non ha funzionato:", "Não funcionou:"],
}


class SetupError(Exception):
    def __init__(self, code, detail=""):
        super().__init__(f"{code} {detail}".strip())
        self.code = code


class Registry:
    """The "Installed apps" entry of the current user."""

    def add(self, values):
        import winreg

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REGISTRY_KEY) as key:
            for name, value in values.items():
                kind = winreg.REG_DWORD if isinstance(value, int) else winreg.REG_SZ
                winreg.SetValueEx(key, name, 0, kind, value)

    def remove(self):
        import winreg

        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, REGISTRY_KEY)
        except FileNotFoundError:
            pass


def _in_use(path: Path) -> bool:
    """A running program cannot be opened for writing."""
    if not path.exists():
        return False
    try:
        with open(path, "r+b"):
            return False
    except PermissionError:
        return True


def _relative(name: str) -> Path | None:
    """A path that stays inside the folder it is joined to, or ``None``."""
    parts = PurePosixPath(name.replace("\\", "/")).parts
    if not parts or any(part == ".." or ":" in part or part.startswith("/") for part in parts):
        return None
    return Path(*parts)


def _delete(path: Path) -> None:
    """A program that has just ended may hold its own file for a moment."""
    for attempt in range(20):
        try:
            return path.unlink(missing_ok=True)
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.25)


def _remove_installed(target: Path) -> None:
    manifest = target / MANIFEST
    try:
        names = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    folders = set()
    for name in names:
        relative = _relative(str(name))
        if relative is None or relative.parts[0].lower() == "data":
            continue
        _delete(target / relative)
        folders.update(target / parent for parent in relative.parents if parent.parts)
    manifest.unlink(missing_ok=True)
    for folder in sorted(folders, key=lambda f: len(f.parts), reverse=True):
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()


def _powershell(script: str, **values: str) -> None:
    """Paths travel in the environment, so no character in them is read as code."""
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], check=True,
                   env={**os.environ, **values}, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)


def _create_shortcut(exe: Path, menu: Path) -> None:
    _powershell("$ErrorActionPreference = 'Stop'; $l = (New-Object -ComObject WScript.Shell)"
                ".CreateShortcut($env:BT_LINK); $l.TargetPath = $env:BT_EXE; "
                "$l.WorkingDirectory = $env:BT_DIR; $l.Save()",
                BT_LINK=str(menu / "Bottega.lnk"), BT_EXE=str(exe), BT_DIR=str(exe.parent))


def _remove_shortcut(exe: Path, menu: Path) -> None:
    """Only if it points to this installation: a portable copy may have its own."""
    link = menu / "Bottega.lnk"
    if link.exists():
        _powershell("$l = (New-Object -ComObject WScript.Shell).CreateShortcut($env:BT_LINK); "
                    "if ($l.TargetPath -eq $env:BT_EXE) { Remove-Item -LiteralPath $env:BT_LINK }",
                    BT_LINK=str(link), BT_EXE=str(exe))


def install(payload: Path, target: Path, menu: Path, registry) -> None:
    exe = target / "Bottega.exe"
    if _in_use(exe):
        raise SetupError("running")
    with zipfile.ZipFile(payload) as z:
        files = []
        for info in z.infolist():
            if info.is_dir():
                continue
            relative = _relative(info.filename.removeprefix("Bottega/"))
            if relative is None or relative.parts[0].lower() == "data":
                raise SetupError("failed", info.filename)
            files.append((info, relative))
        target.mkdir(parents=True, exist_ok=True)
        _remove_installed(target)
        # written first: an interrupted installation can still be removed
        (target / MANIFEST).write_text(json.dumps([r.as_posix() for _, r in files]), encoding="utf-8")
        for info, relative in files:
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as source, open(destination, "wb") as out:
                shutil.copyfileobj(source, out)
    _create_shortcut(exe, menu)
    registry.add({
        "DisplayName": "Bottega",
        "DisplayIcon": str(exe),
        "InstallLocation": str(target),
        "UninstallString": f'"{target / "uninstall.exe"}"',
        "EstimatedSize": sum(info.file_size for info, _ in files) // 1024,
        "NoModify": 1,
        "NoRepair": 1,
    })


def uninstall(target: Path, menu: Path, registry) -> None:
    exe = target / "Bottega.exe"
    if _in_use(exe):
        raise SetupError("running")
    _remove_shortcut(exe, menu)
    _remove_installed(target)
    registry.remove()
    if target.is_dir() and not any(target.iterdir()):
        target.rmdir()


# --- the two programs ----------------------------------------------------------------------------

def _language() -> int:
    primary = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
    return {0x10: 1, 0x16: 2}.get(primary, 0)


def _text(key: str) -> str:
    return TEXT[key][_language()]


def _box(message: str, question: bool = False) -> bool:
    user32 = ctypes.windll.user32
    user32.MessageBoxW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT]
    flags = 0x21 if question else 0x40  # OK and Cancel with a question mark, or OK with information
    return user32.MessageBoxW(None, message, "Bottega", flags | 0x10000) == 1


def _start_menu() -> Path:
    return Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs"


def main() -> int:
    try:
        if ctypes.windll.shell32.IsUserAnAdmin():
            raise SetupError("admin")
        payload = Path(getattr(sys, "_MEIPASS", "")) / "payload.zip"
        if payload.is_file():
            target = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Bottega"
            if _box(_text("ask_install"), question=True):
                install(payload, target, _start_menu(), Registry())
                _box(_text("installed"))
                os.startfile(target / "Bottega.exe")
        elif len(sys.argv) < 2:
            # A program cannot delete itself: continue from a copy in the temporary folder.
            copy = Path(tempfile.mkdtemp(prefix="bottega-uninstall-")) / "uninstall.exe"
            shutil.copy(sys.executable, copy)
            subprocess.Popen([str(copy), str(Path(sys.executable).parent)], cwd=str(copy.parent),
                             env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})
        else:
            target = Path(sys.argv[1])
            if (target / MANIFEST).is_file() and _box(_text("ask_uninstall"), question=True):
                time.sleep(1)  # the program that started this one is still closing
                uninstall(target, _start_menu(), Registry())
                data = target / "data"
                _box(f"{_text('uninstalled')}\n{data}" if data.is_dir() else _text("removed"))
    except SetupError as error:
        _box(_text(error.code) if error.code != "failed" else f"{_text('failed')} {error}")
        return 1
    except Exception as error:  # a windowed program has nowhere else to say it
        _box(f"{_text('failed')} {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
