"""TerminalManager against real shells.

Interactive PowerShell is never started: it can write the user's history. Git Bash always gets
a temporary HOME.
"""

import base64
import ctypes
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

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
    # The command travels in the environment: MSYS drops backslashes of the command line.
    program, args = build_cmdline("Git Bash", 'echo "a b"')
    assert "echo" not in args and "$BOTTEGA_CMD" in args and "--noprofile" in args
    program, args = build_cmdline("Git Bash", "")
    assert "--rcfile" in args and args.endswith(" -i")
    program, args = build_cmdline("PowerShell", "dir")
    assert args.startswith("-NoLogo -EncodedCommand ")
    script = base64.b64decode(args.split()[-1]).decode("utf-16-le")
    assert "\ndir\nif ($?) { exit 0 }" in script and "Set-Location" in script.split("\ndir\n")[0]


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


def test_console_children_end_with_the_command(manager, recorder, tmp_path):
    """Closing the pseudo console ends what is attached to it: ``start /b`` does not outlive."""
    port = free_port()
    program = sys.executable.replace("\\", "/")
    command = f'start /b "" "{program}" -m http.server {port} --bind 127.0.0.1 >nul 2>&1 & ping -n 3 127.0.0.1 >nul'
    manager.start("s", "CMD", str(tmp_path), command)
    assert wait_until(lambda: port_open(port), 20)
    assert wait_until(lambda: "s" in recorder.codes, 20)
    assert manager.running_count() == 0
    assert wait_until(lambda: not port_open(port), timeout=10)


# A server without a console, as a window program is. It leaves by itself or when told to.
DETACHED_SERVER = """
import socket, sys
with socket.socket() as server:
    server.bind(("127.0.0.1", int(sys.argv[1])))
    server.listen()
    server.settimeout(30)
    while True:
        connection, _ = server.accept()
        with connection:
            if connection.recv(4) == b"quit":
                break
"""
LAUNCHER = """
import subprocess, sys
subprocess.Popen([sys.executable, "server.py", sys.argv[1]], creationflags=subprocess.DETACHED_PROCESS,
                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
"""


@pytest.mark.parametrize("stop", ["kill", "kill_all"])
def test_what_a_finished_command_opened_is_left_alone(manager, recorder, tmp_path, stop):
    port = free_port()
    (tmp_path / "server.py").write_text(DETACHED_SERVER, encoding="utf-8")
    (tmp_path / "launch.py").write_text(LAUNCHER, encoding="utf-8")
    manager.start("s", "CMD", str(tmp_path), f'"{sys.executable}" launch.py {port}')
    try:
        assert wait_until(lambda: "s" in recorder.codes, 20)
        assert wait_until(lambda: port_open(port), 20), recorder.text()
        manager.kill("s") if stop == "kill" else manager.kill_all()
        time.sleep(0.5)
        assert port_open(port)
    finally:
        if port_open(port):
            with socket.create_connection(("127.0.0.1", port), timeout=2) as client:
                client.sendall(b"quit")


def test_kill_after_the_shell_exited_but_before_the_reader_noticed(manager, recorder, tmp_path, monkeypatch):
    released, terminated = [], []
    monkeypatch.setattr(terminal.win32, "release", released.append)
    monkeypatch.setattr(terminal.win32, "terminate_job", terminated.append)
    hold = threading.Event()
    read = TerminalManager._read
    monkeypatch.setattr(TerminalManager, "_read", lambda self, s: (hold.wait(20), read(self, s)))
    manager.start("s", "CMD", str(tmp_path), "exit 0")
    session = manager._sessions["s"]
    assert wait_until(lambda: terminal.win32.has_exited(session.process), 20)
    manager.kill("s")
    hold.set()
    assert len(released) == 1 and terminated == []


def test_a_child_that_cannot_be_adopted_is_stopped(monkeypatch, tmp_path):
    program = sys._base_executable
    # The child's number comes from the parent: its console host is a child too, born first,
    # so "the parent has a child" does not mean that this one exists. The pause makes it so.
    code = (f"import subprocess, time; time.sleep(0.3); child = subprocess.Popen("
            f"[{program!r}, '-c', 'import time; time.sleep(30)'], creationflags=subprocess.CREATE_NO_WINDOW);"
            " print(child.pid, flush=True); time.sleep(30)")
    parent = subprocess.Popen([program, "-c", code], cwd=tmp_path, stdout=subprocess.PIPE,
                              creationflags=subprocess.CREATE_NO_WINDOW)
    job = terminal.win32.create_job()
    stopped = []
    terminate = terminal.win32.terminate_process

    def record(handle):
        stopped.append(handle)
        terminate(handle)

    monkeypatch.setattr(terminal.win32, "assign", lambda job, handle: False)
    monkeypatch.setattr(terminal.win32, "terminate_process", record)
    process = terminal.win32.open_process(parent.pid)
    survivor = None
    try:
        child = int(parent.stdout.readline())
        survivor = terminal.win32.open_process(child)
        assert child in (pid for pid, _ in terminal.win32._processes())
        terminal.win32.adopt_descendants(job, parent.pid, process)
        assert stopped
        assert wait_until(lambda: child not in (pid for pid, _ in terminal.win32._processes()), 10)
        assert wait_until(lambda: not any(of == parent.pid for _, of in terminal.win32._processes()), 10)
        assert parent.poll() is None
    finally:
        parent.kill()
        parent.wait()
        parent.stdout.close()
        if survivor:  # only if the test failed
            if not terminal.win32.has_exited(survivor):
                terminate(survivor)
            terminal.win32.close(survivor)
        terminal.win32.close(process)
        terminal.win32.close(job)


BACKSLASHES = r"""printf '%s\n' 'C:\Users\\x\\\y' "a\"b" 'fim'"""


def test_git_bash_keeps_backslashes_and_quotes(run, tmp_path):
    out, code = run("Git Bash", BACKSLASHES, tmp_path)
    assert code == 0, out
    assert r"C:\Users\\x\\\y" in out and 'a"b' in out and "fim" in out


def test_git_bash_does_not_leave_its_variables_behind(run, tmp_path):
    out, code = run("Git Bash", 'echo "left:[${BOTTEGA_CMD-}${BOTTEGA_INIT-}]"', tmp_path)
    assert code == 0 and "left:[]" in out, out


def files_in(folder):
    return {str(f.relative_to(folder)): f.read_bytes() for f in folder.rglob("*") if f.is_file()}


RC = """export FROM_RC=yes-from-rc
export PROMPT_COMMAND='history -a'
HISTSIZE=100
HISTFILESIZE=100
"""


def test_git_bash_command_reads_the_user_files_and_writes_nothing(run, home, tmp_path):
    (home / ".bashrc").write_text(RC, encoding="ascii", newline="\n")
    before = files_in(home)
    out, code = run("Git Bash", 'echo "$FROM_RC"; git --version && ls / >/dev/null && echo tools-ok', tmp_path)
    assert code == 0 and "yes-from-rc" in out and "git version" in out and "tools-ok" in out, out
    assert files_in(home) == before


def test_interactive_git_bash_writes_nothing(manager, recorder, home, tmp_path):
    """Safe to start: HOME is the temporary folder."""
    (home / ".bashrc").write_text(RC, encoding="ascii", newline="\n")
    (home / ".bash_history").write_text("old\n" * 500, encoding="ascii", newline="\n")
    before = files_in(home)
    manager.start("s", "Git Bash", str(tmp_path))
    assert wait_until(lambda: "$ " in recorder.text(), 20), recorder.text()
    manager.write("s", 'echo "$FROM_RC" $((6*7)); git --version; echo "[$HISTFILE]"\r')
    assert wait_until(lambda: "yes-from-rc 42" in recorder.text() and "git version" in recorder.text(), 20)
    assert wait_until(lambda: "[/dev/null]" in recorder.text(), 20), recorder.text()
    manager.write("s", "exit\r")
    assert wait_until(lambda: "s" in recorder.codes, 20), recorder.text()
    assert files_in(home) == before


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


@pytest.mark.parametrize("folder", [r"\\server\share\project", "//server/share"])
def test_cmd_refuses_a_network_folder(manager, monkeypatch, folder):
    """CMD would silently run in C:\\Windows instead."""
    monkeypatch.setattr(terminal.os.path, "isdir", lambda path: True)
    spawned = []
    monkeypatch.setattr(manager, "_spawn", lambda *a: spawned.append(a))
    for command in ("dir", ""):
        with pytest.raises(TerminalError) as error:
            manager.start("s", "CMD", folder, command)
        assert error.value.code == "cwd_unc"
    assert spawned == []


def powershell_profile(monkeypatch, profile):
    """Run ``profile`` before the script, as a profile file would (the user's are not ours)."""
    real = terminal.build_cmdline

    def with_profile(shell, command):
        program, arguments = real(shell, command)
        head, encoded = arguments.rsplit(" ", 1)
        script = profile + "\n" + base64.b64decode(encoded).decode("utf-16-le")
        return program, f"{head} {base64.b64encode(script.encode('utf-16-le')).decode('ascii')}"

    monkeypatch.setattr(terminal, "build_cmdline", with_profile)


@pytest.mark.parametrize("name", ["pasta com espaço", "it's [1] & ‘x’ $y"])
def test_powershell_returns_to_the_folder_after_the_profile(run, monkeypatch, tmp_path, name):
    folder = tmp_path / name
    folder.mkdir()
    (folder / "marker.txt").write_text("in-the-folder", encoding="utf-8")
    powershell_profile(monkeypatch, "Set-Location -LiteralPath $env:SystemRoot")
    out, code = run("PowerShell", "cat marker.txt; echo \"left:[$env:BOTTEGA_CWD]\"", folder)
    assert "in-the-folder" in out and "left:[]" in out and code == 0, out


def test_powershell_does_not_run_outside_the_folder(run, monkeypatch, tmp_path):
    powershell_profile(monkeypatch, "$env:BOTTEGA_CWD = Join-Path $env:BOTTEGA_CWD 'gone'")
    out, code = run("PowerShell", "echo ('should' + '-not-run')", tmp_path)
    assert "should-not-run" not in out and code != 0, out


@pytest.mark.parametrize("name", ["pasta com espaço", "it's [1] & $y"])
def test_git_bash_returns_to_the_folder_after_the_profile(run, home, tmp_path, name):
    folder = tmp_path / name
    folder.mkdir()
    (folder / "marker.txt").write_text("in-the-folder", encoding="utf-8")
    (home / ".bashrc").write_text("cd /\ncd() { :; }\n", encoding="ascii", newline="\n")
    out, code = run("Git Bash", 'cat marker.txt; echo "left:[${BOTTEGA_CWD-}]"', folder)
    assert "in-the-folder" in out and "left:[]" in out and code == 0, out


def test_git_bash_does_not_run_outside_the_folder(run, home, tmp_path):
    (home / ".bashrc").write_text("BOTTEGA_CWD=$BOTTEGA_CWD/gone\n", encoding="ascii", newline="\n")
    out, code = run("Git Bash", "echo should''-not-run", tmp_path)
    assert "should-not-run" not in out and code != 0, out


def child_environment(shell="CMD"):
    block = terminal._environment(shell, "x", "C:\\")
    return dict(entry.split("=", 1) for entry in block.split("\0") if entry)


def test_a_packaged_application_does_not_leak_its_own_variables(monkeypatch, tmp_path):
    bundle = tmp_path / "_internal"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle), raising=False)
    for name in ("QT_PLUGIN_PATH", "QML2_IMPORT_PATH", "_PYI_APPLICATION_HOME_DIR", "_PYI_ARCHIVE_FILE"):
        monkeypatch.setenv(name, str(bundle))
    monkeypatch.setenv("PATH", os.pathsep.join(
        [str(bundle), str(bundle).upper() + "\\", str(bundle / "PySide6"), str(tmp_path), r"C:\Windows"]))
    env = child_environment()
    assert not {"QT_PLUGIN_PATH", "QML2_IMPORT_PATH"} & env.keys()
    assert not [name for name in env if name.startswith("_PYI_")]
    assert env["PATH"].split(os.pathsep) == [str(tmp_path), r"C:\Windows"]


def test_variables_of_the_user_are_kept_outside_a_package(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_PLUGIN_PATH", str(tmp_path))
    assert child_environment()["QT_PLUGIN_PATH"] == str(tmp_path)


def test_the_virtual_environment_of_the_application_is_not_passed_on(monkeypatch, tmp_path):
    ours = Path(terminal.__file__).resolve().parents[2] / ".venv" / "Scripts"
    active = tmp_path / "venv"
    monkeypatch.setenv("VIRTUAL_ENV", str(active))
    monkeypatch.setenv("PATH", os.pathsep.join(
        [str(ours), str(active / "Scripts") + "\\", str(tmp_path), r"C:\Windows"]))
    env = child_environment()
    assert "VIRTUAL_ENV" not in env
    assert env["PATH"].split(os.pathsep) == [str(tmp_path), r"C:\Windows"]


def test_the_dll_folder_of_a_package_is_not_inherited(monkeypatch, tmp_path):
    kernel32 = ctypes.WinDLL("kernel32")

    def current():
        buffer = ctypes.create_unicode_buffer(1024)
        kernel32.GetDllDirectoryW(1024, buffer)
        return buffer.value

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    kernel32.SetDllDirectoryW(str(tmp_path))
    try:
        with terminal._default_dll_folder():
            assert current() == ""
        assert current() == str(tmp_path)
    finally:
        kernel32.SetDllDirectoryW(None)


def test_a_package_built_inside_a_project_drops_that_venv(monkeypatch, tmp_path):
    """PyInstaller deletes VIRTUAL_ENV before the application runs; the PATH entry stays."""
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / "dist" / "App" / "_internal"), raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "dist" / "App" / "App.exe"))
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)
    other = tmp_path / "elsewhere" / ".venv" / "Scripts"
    monkeypatch.setenv("PATH", os.pathsep.join([str(tmp_path / ".venv" / "Scripts"), str(other)]))
    assert child_environment()["PATH"] == str(other)
