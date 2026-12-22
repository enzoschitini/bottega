"""The batch files that make the zip and, inside it, the Start menu shortcut.

Nothing is built here and nothing reaches the real Start menu: BOTTEGA_SHORTCUT_DIR moves it.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def run(script, *args, env=None):
    # quoted as a whole, the way Explorer starts a batch file: cmd /c alone breaks on "&" in the path
    line = " ".join(f'"{part}"' for part in (script, *args))
    return subprocess.run(f'cmd /s /c "{line}"', capture_output=True, text=True, errors="replace",
                          stdin=subprocess.DEVNULL, env={**os.environ, **(env or {})}, timeout=60)


@pytest.mark.parametrize("args", [[], ["relative\\folder"]])
def test_make_zip_refuses_a_missing_or_relative_folder(args):
    result = run(SCRIPTS / "make-zip.bat", *args)
    assert result.returncode != 0 and "full path" in result.stdout


def test_make_zip_asks_for_the_folder_and_checks_the_answer():
    result = subprocess.run(["cmd", "/c", str(SCRIPTS / "make-zip.bat")], input="relative\n\n", capture_output=True,
                            text=True, errors="replace", timeout=60)
    assert result.returncode != 0 and "Full path of the folder" in result.stdout


def test_shortcut_is_created_and_removed(tmp_path):
    app = tmp_path / "my apps & (tools)" / "Bottega"
    menu = tmp_path / "menu"
    app.mkdir(parents=True)
    menu.mkdir()
    (app / "Bottega.exe").write_bytes(b"")
    for name in ("Create shortcut.bat", "Remove shortcut.bat"):
        shutil.copy(SCRIPTS / "package" / name, app / name)
    env = {"BOTTEGA_SHORTCUT_DIR": str(menu)}

    assert run(app / "Create shortcut.bat", env=env).returncode == 0
    assert (menu / "Bottega.lnk").is_file()
    assert run(app / "Remove shortcut.bat", env=env).returncode == 0
    assert not (menu / "Bottega.lnk").exists()


def test_shortcut_needs_the_app_beside_it(tmp_path):
    shutil.copy(SCRIPTS / "package" / "Create shortcut.bat", tmp_path)
    result = run(tmp_path / "Create shortcut.bat", env={"BOTTEGA_SHORTCUT_DIR": str(tmp_path)})
    assert result.returncode != 0 and not (tmp_path / "Bottega.lnk").exists()
