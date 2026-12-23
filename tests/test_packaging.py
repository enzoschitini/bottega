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


def project(tmp_path, *names):
    """A copy of the named scripts in a throwaway project whose path has spaces and "&"."""
    root = tmp_path / "my apps & (tools)"
    (root / "scripts").mkdir(parents=True)
    for name in names:
        shutil.copy(SCRIPTS / name, root / "scripts" / name)
    return root


def write(root, *names):
    for name in names:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(b"x")


def test_clean_removes_the_programs_and_keeps_the_data(tmp_path):
    root = project(tmp_path, "clean.bat")
    programs = ["dist/Bottega/Bottega.exe", "dist/Bottega/_internal/a.dll", "dist/old-v1/Bottega.exe",
                "dist/v10/Bottega/Bottega.exe", "dist/Bottega.zip", "dist/Bottega-Setup.exe",
                ".cache/package/dist/Bottega/Bottega.exe", ".cache/pyinstaller/x"]
    kept = ["dist/Bottega/data/data.json", "dist/data-backup/data.json", "data/data.json", ".cache/uv/x"]
    write(root, *programs, *kept)

    result = run(root / "scripts" / "clean.bat")

    assert result.returncode == 0, result.stdout + result.stderr
    assert [name for name in programs if (root / name).exists()] == []
    assert [name for name in kept if not (root / name).exists()] == []
    assert not (root / "dist" / "v10").exists()


def test_clean_keeps_data_saved_by_the_staging_copy(tmp_path):
    root = project(tmp_path, "clean.bat")
    write(root, ".cache/package/dist/Bottega/data/data.json")

    result = run(root / "scripts" / "clean.bat")

    assert result.returncode != 0
    assert (root / ".cache/package/dist/Bottega/data/data.json").is_file()


def test_build_writes_to_the_dist_folder_of_the_project(tmp_path):
    root = project(tmp_path, "build.bat")
    (root / "scripts" / "make-zip.bat").write_text('@echo "OUT=%~f1"\n@exit /b 3\n')

    result = run(root / "scripts" / "build.bat")

    assert result.returncode == 3
    assert f'OUT={root / "dist"}' in result.stdout


def test_dev_starts_the_app_from_the_project_folder(tmp_path):
    root = project(tmp_path, "dev.bat")
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "uv.bat").write_text('@echo "%CD%" %*\n')

    result = run(root / "scripts" / "dev.bat", env={"PATH": f'{tools};{os.environ["PATH"]}'})

    assert result.returncode == 0, result.stdout + result.stderr
    assert f'"{root}" run python -m bottega' in result.stdout
