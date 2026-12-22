"""TerminalManager against real shells.

Interactive sessions are only ever started with CMD: interactive PowerShell and bash write the
user's history files.
"""

import base64
import subprocess
import sys
import threading
import time

import pytest

from bottega.core import terminal
from bottega.core.terminal import SHELLS, TerminalError, TerminalManager, build_cmdline

from helpers import free_port, port_open, wait_until


class Recorder:
    def __init__(self):
        self.chunks: dict[str, list[str]] = {}
        self.codes: dict[str, int] = {}
        self.lock = threading.Lock()

    def output(self, sid, data):
        with self.lock:
            self.chunks.setdefault(sid, []).append(data)

    def exit(self, sid, code):
        with self.lock:
            self.codes[sid] = code

    def text(self, sid="s"):
        with self.lock:
            return "".join(self.chunks.get(sid, []))


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    """Git Bash may create files in the home folder at login: give it a throwaway one."""
    path = tmp_path / "home"
    path.mkdir()
    monkeypatch.setenv("HOME", str(path))
    return path


@pytest.fixture
def recorder():
    return Recorder()


@pytest.fixture
def manager(recorder):
    instance = TerminalManager(recorder.output, recorder.exit)
    yield instance
    instance.kill_all()


@pytest.fixture
def run(manager, recorder):
    count = iter(range(100))

    def _run(shell, command, cwd):
        sid = f"run{next(count)}"
        manager.start(sid, shell, str(cwd), command)
        assert wait_until(lambda: sid in recorder.codes, 20), f"timeout: {recorder.text(sid)!r}"
        return recorder.text(sid), recorder.codes[sid]

    return _run


@pytest.mark.parametrize("shell", SHELLS)
def test_runs_and_reports_exit_code(run, shell, tmp_path):
    out, code = run(shell, "echo ola", tmp_path)
    assert "ola" in out and code == 0
    assert run(shell, "exit 3", tmp_path)[1] == 3


@pytest.mark.parametrize("shell", SHELLS)
def test_special_characters_survive(run, shell, tmp_path):
    folder = tmp_path / "pasta com espaço"
    folder.mkdir()
    out, _ = run(shell, 'echo "a & b ção 100%"', folder)
    assert "a & b ção 100%" in out


@pytest.mark.parametrize("shell", SHELLS)
def test_command_runs_in_the_folder(run, shell, tmp_path):
    folder = tmp_path / "pasta com espaço"
    folder.mkdir()
    (folder / "marker.txt").write_text("in-the-folder", encoding="utf-8")
    out, code = run(shell, "cat marker.txt" if shell != "CMD" else "type marker.txt", folder)
    assert "in-the-folder" in out and code == 0


def test_quoted_program_path_with_spaces_in_cmd(run, tmp_path):
    folder = tmp_path / "a b"
    folder.mkdir()
    (folder / "say hi.cmd").write_text('@echo "hi:%~1"\n', encoding="ascii")
    out, code = run("CMD", f'"{folder / "say hi.cmd"}" "x & y"', tmp_path)
    assert '"hi:x & y"' in out and code == 0


def test_native_exit_code_in_powershell(run, tmp_path):
    assert run("PowerShell", "cmd /c exit 7", tmp_path)[1] == 7


def test_exit_code_259_is_not_taken_for_a_running_process(run, tmp_path):
    assert run("CMD", "exit 259", tmp_path)[1] == 259


def test_large_output_arrives_whole(run, tmp_path):
    out, code = run("CMD", "for /l %i in (1,1,3000) do @echo line%i", tmp_path)
    assert code == 0 and "line1\r\n" in out and "line3000" in out


def test_command_lines(monkeypatch):
    monkeypatch.setattr(terminal, "find_shell", lambda shell: shell)
    assert build_cmdline("CMD", 'echo "a"') == ("CMD", '/d /s /c "echo "a""')
    assert build_cmdline("CMD", "") == ("CMD", "/d")
    assert build_cmdline("Git Bash", 'echo "a b"') == ("Git Bash", '--login -c "echo \\"a b\\""')
    assert build_cmdline("Git Bash", "") == ("Git Bash", "--login -i")
    program, args = build_cmdline("PowerShell", "dir")
    assert args.startswith("-NoLogo -EncodedCommand ")
    script = base64.b64decode(args.split()[-1]).decode("utf-16-le")
    assert script.startswith("dir\nif ($?) { exit 0 }")


def test_interactive_powershell_does_not_save_history(monkeypatch):
    monkeypatch.setattr(terminal, "find_shell", lambda shell: shell)
    _, args = build_cmdline("PowerShell", "")
    assert "-NoExit" in args and "-HistorySaveStyle SaveNothing" in args


@pytest.mark.parametrize("shell", SHELLS)
def test_kill_frees_the_port_of_a_child(manager, shell, tmp_path):
    port = free_port()
    program = sys.executable.replace("\\", "/")
    call = "& " if shell == "PowerShell" else ""
    manager.start("s", shell, str(tmp_path), f'{call}"{program}" -m http.server {port} --bind 127.0.0.1')
    assert wait_until(lambda: port_open(port), timeout=20)
    assert manager.running_count() == 1
    manager.kill("s")
    assert wait_until(lambda: not port_open(port), timeout=10)
    assert manager.running_count() == 0


def test_a_background_child_is_stopped_with_the_session(manager, recorder, tmp_path):
    """The shell has finished, but what it left running still belongs to the session."""
    port = free_port()
    program = sys.executable.replace("\\", "/")
    command = f'start /b "" "{program}" -m http.server {port} --bind 127.0.0.1 >nul 2>&1 & ping -n 3 127.0.0.1 >nul'
    manager.start("s", "CMD", str(tmp_path), command)
    assert wait_until(lambda: "s" in recorder.codes, 20)
    assert manager.running_count() == 0
    manager.kill("s")
    assert wait_until(lambda: not port_open(port), timeout=10)


def test_kill_all_stops_everything(manager, tmp_path):
    ports = [free_port(), free_port()]
    program = sys.executable.replace("\\", "/")
    for port in ports:
        manager.start(str(port), "CMD", str(tmp_path), f'"{program}" -m http.server {port} --bind 127.0.0.1')
    assert wait_until(lambda: all(map(port_open, ports)), timeout=20)
    manager.kill_all()
    assert wait_until(lambda: not any(map(port_open, ports)), timeout=10)
    assert manager.running_count() == 0


def test_kill_leaves_other_processes_alone(manager, tmp_path):
    outsider = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"], cwd=tmp_path,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    try:
        manager.start("s", "CMD", str(tmp_path), "ping -n 60 127.0.0.1")
        manager.kill("s")
        manager.start("t", "CMD", str(tmp_path), "ping -n 60 127.0.0.1")
        manager.kill_all()
        time.sleep(0.3)
        assert outsider.poll() is None
    finally:
        outsider.kill()
        outsider.wait()


def test_interactive_session_accepts_input(manager, recorder, tmp_path):
    manager.start("s", "CMD", str(tmp_path))
    assert manager.running_count() == 0  # free sessions do not count
    assert wait_until(lambda: ">" in recorder.text(), timeout=15)
    manager.write("s", "set /a 6*7\r")
    assert wait_until(lambda: "42" in recorder.text(), timeout=15)


def test_ctrl_c_interrupts(manager, recorder, tmp_path):
    manager.start("s", "CMD", str(tmp_path), "ping -t 127.0.0.1")
    assert wait_until(lambda: "TTL" in recorder.text(), timeout=15)
    manager.write("s", "\x03")
    assert wait_until(lambda: "s" in recorder.codes, timeout=10), recorder.text()


def test_resize_reaches_the_program(manager, recorder, tmp_path):
    manager.start("s", "CMD", str(tmp_path), "", 80, 24)
    assert wait_until(lambda: ">" in recorder.text(), timeout=15)
    manager.resize("s", 101, 31)
    manager.write("s", "mode con\r")
    assert wait_until(lambda: "101" in recorder.text() and "31" in recorder.text(), timeout=15)


def test_unknown_or_finished_sessions_are_ignored(run, manager, tmp_path):
    run("CMD", "echo done", tmp_path)
    for sid in ("run0", "nothing"):
        manager.write(sid, "x")
        manager.resize(sid, 10, 10)
        manager.kill(sid)


def test_missing_folder(manager, tmp_path):
    for folder in (str(tmp_path / "nao-existe"), ""):
        with pytest.raises(TerminalError) as error:
            manager.start("s", "CMD", folder, "dir")
        assert error.value.code == "cwd_missing"


def test_missing_shell(manager, monkeypatch, tmp_path):
    monkeypatch.setattr(terminal, "find_git_bash", lambda: None)
    with pytest.raises(TerminalError) as error:
        manager.start("s", "Git Bash", str(tmp_path), "dir")
    assert error.value.code == "shell_missing"
    assert manager.available_shells() == ["PowerShell", "CMD"]


def test_git_bash_is_not_taken_from_the_path(monkeypatch, tmp_path):
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "bash.exe").write_bytes(b"")
    monkeypatch.setenv("PATH", str(fake))
    found = terminal.find_git_bash()
    assert found is None or not found.startswith(str(fake))


def test_failing_to_contain_the_process_stops_it(manager, monkeypatch, tmp_path):
    seen = []

    def refuse(job, handle):
        seen.append(handle)
        return False

    monkeypatch.setattr(terminal.win32, "assign", refuse)
    with pytest.raises(TerminalError) as error:
        manager.start("s", "CMD", str(tmp_path), "ping -n 60 127.0.0.1")
    assert error.value.code == "start_failed"
    assert seen and manager.running_count() == 0
