# PyInstaller: a folder (no single file, no installer). Run it through scripts/build.ps1.
import os
import sys
from pathlib import Path

import pefile  # comes with PyInstaller on Windows
import winpty

root = Path(SPECPATH)
winpty_dir = Path(winpty.__file__).parent

analysis = Analysis(
    [str(root / "bottega" / "__main__.py")],
    pathex=[str(root)],
    # pywinpty starts these two programs and loads the DLLs from its own folder.
    binaries=[(str(winpty_dir / name), "winpty")
              for name in ("conpty.dll", "OpenConsole.exe", "winpty.dll", "winpty-agent.exe")],
    datas=[
        (str(root / "bottega" / "ui"), "bottega/ui"),
        (str(root / "bottega" / "core" / "gitbash.sh"), "bottega/core"),
    ],
    excludes=["pytest", "pytestqt", "PyInstaller", "tkinter"],
)

# --- keep the package to what the application uses ----------------------------------------

# PyInstaller also resolves DLLs through PATH and may take another program's (Git's OpenSSL).
# Only files of the project, its Python and Windows itself go into the package.
_ROOTS = tuple(os.path.normcase(os.path.realpath(folder)) + os.sep
               for folder in (root, sys.base_prefix, sys.prefix, os.environ["SystemRoot"]))
# No QML, developer tools or debug builds; only the languages of the interface.
_UNUSED = ("pyside6/qml/", "pyside6/plugins/qmltooling/", "/qtvirtualkeyboardplugin.dll",
           "/imageformats/qpdf.dll", ".debug.pak", ".debug.bin", "qtwebengine_devtools_resources")
_LOCALES = {"en-us.pak", "en-gb.pak", "it.pak", "pt-br.pak", "pt-pt.pak",
            "qtbase_it.qm", "qtbase_pt_br.qm", "qtbase_pt_pt.qm"}


def _wanted(entry) -> bool:
    name, source = entry[0].replace("\\", "/").lower(), entry[1]
    if source and os.path.isfile(source):
        if not os.path.normcase(os.path.realpath(source)).startswith(_ROOTS):
            return False
    if any(part in name for part in _UNUSED):
        return False
    if "pyside6/translations/" in name:
        return name.rsplit("/", 1)[1] in _LOCALES
    return True


def _imports(path: str) -> list[str]:
    image = pefile.PE(path, fast_load=True)
    image.parse_data_directories(directories=[
        pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
        pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT"]])
    entries = [*getattr(image, "DIRECTORY_ENTRY_IMPORT", []),
               *getattr(image, "DIRECTORY_ENTRY_DELAY_IMPORT", [])]
    image.close()
    return [entry.dll.decode().lower() for entry in entries]


def _without_unused_qt(binaries: list) -> list:
    """Drop the Qt libraries that nothing left in the package imports."""
    qt = {Path(entry[0]).name.lower(): entry for entry in binaries
          if Path(entry[0]).name.lower().startswith("qt6")}
    pending = [entry[1] for entry in binaries if Path(entry[0]).name.lower() not in qt]
    needed = set()
    while pending:
        for name in _imports(pending.pop()):
            if name in qt and name not in needed:
                needed.add(name)
                pending.append(qt[name][1])
    return [entry for entry in binaries
            if Path(entry[0]).name.lower() not in qt or Path(entry[0]).name.lower() in needed]


analysis.binaries = _without_unused_qt([entry for entry in analysis.binaries if _wanted(entry)])
analysis.datas = [entry for entry in analysis.datas if _wanted(entry)]

pyz = PYZ(analysis.pure)
exe = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="Bottega",
    console=False,
    icon=str(root / "bottega" / "ui" / "logo.ico"),
    upx=False,
    uac_admin=False,
)
COLLECT(exe, analysis.binaries, analysis.datas, name="Bottega", upx=False)
