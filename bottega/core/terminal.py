"""Runs commands and interactive shells in Windows pseudo consoles.

Every session lives in its own Job Object, so stopping a running one ends the shell and
everything it started, and nothing else: processes are never looked up by name or ended by
number.

A command that ends by itself is not stopped. Console programs it left in the background (as
with ``start /b``) end with it anyway, because its pseudo console is closed; programs with
their own window or no console (an editor, a browser) are released from the job and are never
ended by the application afterwards.
"""

import base64
import contextlib
import ctypes
import os
import sys
import threading
import time
import winreg
from collections.abc import Callable
from ctypes import wintypes
from pathlib import Path

import winpty

from bottega.core import ports

SHELLS: tuple[str, ...] = ("PowerShell", "CMD", "Git Bash")

# The user's profile runs before the command and may change folder: go back, or run nothing.
_POWERSHELL_ENTER = (
    "try { Microsoft.PowerShell.Management\\Set-Location -LiteralPath $env:BOTTEGA_CWD -ErrorAction Stop }\n"
    "catch { Write-Host $_; exit 1 }\n"
    "$env:BOTTEGA_CWD = $null\n"
)
# The exit code of a PowerShell script must be that of the command it ran.
_POWERSHELL_EXIT = "\nif ($?) { exit 0 } elseif ($LASTEXITCODE) { exit $LASTEXITCODE } else { exit 1 }"
# Sessions opened by the application do not add to the user's PowerShell history file.
_POWERSHELL_INTERACTIVE = (
    '-NoLogo -NoExit -Command "try { Set-PSReadLineOption -HistorySaveStyle SaveNothing } catch {}"'
)

_POLL = 0.01  # seconds between reads when there is nothing to read
_GATHER = 0.003  # pause after a small read, so that output arrives in bigger pieces
_BATCH_CHARS = 65536  # a batch is handed over when it is this long
_BATCH_SECONDS = 0.008  # or this old
_DRAIN_IDLE = 0.2  # silence after the process has ended that means all output was read
_DRAIN_LIMIT = 5.0  # a child that keeps printing must not keep the session open for ever
_GIT_BASH_INIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gitbash.sh").replace("\\", "/")
# The command is read from the environment: MSYS drops backslashes of the command line.
_GIT_BASH_COMMAND = ('. "$BOTTEGA_INIT"; builtin cd -- "$BOTTEGA_CWD" || exit 1; '
                     'eval "unset BOTTEGA_INIT BOTTEGA_CMD BOTTEGA_CWD\n$BOTTEGA_CMD"')
# The virtual environment the application itself is developed in.
_OWN_VENV = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                         ".venv", "Scripts")


class TerminalError(Exception):
    """``code`` is one of the error codes of the bridge, also a translation key."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code


# --- shells -------------------------------------------------------------------------------


def _system_file(*parts: str) -> str | None:
    path = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", *parts)
    return path if os.path.isfile(path) else None


def find_git_bash() -> str | None:
    """``bin\\bash.exe`` of Git for Windows. The ``bash`` on the PATH may be another one (WSL)."""
    folders = []
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(hive, r"SOFTWARE\GitForWindows") as key:
                folders.append(winreg.QueryValueEx(key, "InstallPath")[0])
        except OSError:
            pass
    for variable, below in (("ProgramFiles", ""), ("ProgramFiles(x86)", ""), ("LOCALAPPDATA", "Programs")):
        if os.environ.get(variable):
            folders.append(os.path.join(os.environ[variable], below, "Git"))
    for folder in folders:
        path = os.path.join(folder, "bin", "bash.exe")
        if os.path.isfile(path):
            return path
    return None


def find_shell(shell: str) -> str | None:
    """Full path of the executable of one of ``SHELLS``, or None if it is not installed."""
    if shell == "PowerShell":
        return _system_file("WindowsPowerShell", "v1.0", "powershell.exe")
    if shell == "CMD":
        return _system_file("cmd.exe")
    if shell == "Git Bash":
        return find_git_bash()
    return None


def _quote_argument(text: str) -> str:
    """Quote one argument as the C runtime (and MSYS) parses it."""
    quoted, backslashes = [], 0
    for char in text:
        if char == "\\":
            backslashes += 1
            continue
        if char == '"':
            backslashes = backslashes * 2 + 1
        quoted.append("\\" * backslashes + char)
        backslashes = 0
    quoted.append("\\" * (backslashes * 2))
    return '"' + "".join(quoted) + '"'


def build_cmdline(shell: str, command: str) -> tuple[str, str | None]:
    """Executable and arguments. An empty ``command`` gives an interactive shell."""
    program = find_shell(shell)
    if program is None:
        raise TerminalError("shell_missing", shell)
    if shell == "PowerShell":
        if not command:
            return program, _POWERSHELL_INTERACTIVE
        script = (_POWERSHELL_ENTER + command + _POWERSHELL_EXIT).encode("utf-16-le")
        return program, "-NoLogo -EncodedCommand " + base64.b64encode(script).decode("ascii")
    if shell == "CMD":
        # /s strips exactly the outer quotes: the command reaches cmd.exe as it was typed.
        return program, f'/d /s /c "{command}"' if command else "/d"
    if command:  # given to the shell in BOTTEGA_CMD
        return program, "--noprofile --norc -c " + _quote_argument(_GIT_BASH_COMMAND)
    return program, f"--noprofile --rcfile {_quote_argument(_GIT_BASH_INIT)} -i"


def _same_folder(path: str) -> str:
    return os.path.normcase(os.path.normpath(path.strip('"')))


def _remove_own_settings(env: dict[str, str]) -> None:
    """Take out what belongs to the application's process, not to the user's commands."""
    venvs = [_OWN_VENV]
    if active := env.pop("VIRTUAL_ENV", None):
        venvs.append(os.path.join(active, "Scripts"))
    bundle = None
    if getattr(sys, "frozen", False):
        # Set by PyInstaller's bootloader and hooks: they point into the package.
        for name in list(env):
            if name in ("QT_PLUGIN_PATH", "QML2_IMPORT_PATH") or name.startswith("_PYI_"):
                del env[name]
        bundle = _same_folder(sys._MEIPASS)
        # PyInstaller has already deleted VIRTUAL_ENV. A package run from inside the project
        # that built it still has that project's environment on the PATH.
        venvs += [os.path.join(parent, ".venv", "Scripts") for parent in Path(sys.executable).parents]

    unwanted = {_same_folder(folder) for folder in venvs}

    def keep(entry: str) -> bool:
        if not entry:
            return True
        folder = _same_folder(entry)
        inside = bundle is not None and (folder == bundle or folder.startswith(bundle + os.sep))
        return folder not in unwanted and not inside

    if "PATH" in env:
        env["PATH"] = os.pathsep.join(filter(keep, env["PATH"].split(os.pathsep)))


def _environment(shell: str, command: str, cwd: str) -> str:
    env = dict(os.environ)
    _remove_own_settings(env)
    if command and shell == "PowerShell":
        env["BOTTEGA_CWD"] = cwd
    env["TERM"] = "xterm-256color"
    env["COLORTERM"] = "truecolor"
    if shell == "Git Bash":
        env["CHERE_INVOKING"] = "1"  # the profile must not leave the project folder
        env.update(HISTFILE="/dev/null", LESSHISTFILE="-")
        if command:
            env.update(BOTTEGA_INIT=_GIT_BASH_INIT, BOTTEGA_CMD=command,
                       BOTTEGA_CWD=cwd.replace("\\", "/"))
    return "".join(f"{key}={value}\0" for key, value in env.items())


# --- Windows ------------------------------------------------------------------------------


class _BasicLimits(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", wintypes.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", wintypes.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", wintypes.DWORD),
        ("SchedulingClass", wintypes.DWORD),
    ]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _BasicLimits),
        ("IoInfo", ctypes.c_uint64 * 6),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


class _Accounting(ctypes.Structure):
    _fields_ = [
        ("TotalUserTime", ctypes.c_int64),
        ("TotalKernelTime", ctypes.c_int64),
        ("ThisPeriodTotalUserTime", ctypes.c_int64),
        ("ThisPeriodTotalKernelTime", ctypes.c_int64),
        ("TotalPageFaultCount", wintypes.DWORD),
        ("TotalProcesses", wintypes.DWORD),
        ("ActiveProcesses", wintypes.DWORD),
        ("TotalTerminatedProcesses", wintypes.DWORD),
    ]


class _ProcessEntry(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    ]


def _function(library, name, result, *arguments):
    function = getattr(library, name)
    function.restype, function.argtypes = result, arguments
    return function


class _Win32:
    """The few kernel calls needed for Job Objects and process handles."""

    # PROCESS_TERMINATE | SET_QUOTA | QUERY_LIMITED_INFORMATION | SYNCHRONIZE
    ACCESS = 0x0001 | 0x0100 | 0x1000 | 0x00100000

    def __init__(self):
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        handle, dword, boolean, pointer = wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL, ctypes.c_void_p
        self._create_job = _function(k, "CreateJobObjectW", handle, pointer, wintypes.LPCWSTR)
        self._set_job = _function(k, "SetInformationJobObject", boolean, handle, ctypes.c_int, pointer, dword)
        self._assign = _function(k, "AssignProcessToJobObject", boolean, handle, handle)
        self._terminate_job = _function(k, "TerminateJobObject", boolean, handle, wintypes.UINT)
        self._query_job = _function(k, "QueryInformationJobObject", boolean, handle, ctypes.c_int, pointer,
                                    dword, pointer)
        self._in_job = _function(k, "IsProcessInJob", boolean, handle, handle, ctypes.POINTER(boolean))
        self._open = _function(k, "OpenProcess", handle, dword, boolean, dword)
        self._terminate = _function(k, "TerminateProcess", boolean, handle, wintypes.UINT)
        self._wait = _function(k, "WaitForSingleObject", dword, handle, dword)
        self._exit_code = _function(k, "GetExitCodeProcess", boolean, handle, ctypes.POINTER(dword))
        times = ctypes.POINTER(wintypes.FILETIME)
        self._times = _function(k, "GetProcessTimes", boolean, handle, times, times, times, times)
        self._snapshot = _function(k, "CreateToolhelp32Snapshot", handle, dword, dword)
        entry = ctypes.POINTER(_ProcessEntry)
        self._first = _function(k, "Process32FirstW", boolean, handle, entry)
        self._next = _function(k, "Process32NextW", boolean, handle, entry)
        self.close = _function(k, "CloseHandle", boolean, handle)
        self._ctrl_handler = _function(k, "SetConsoleCtrlHandler", boolean, pointer, boolean)
        self.get_dll_folder = _function(k, "GetDllDirectoryW", dword, dword, wintypes.LPWSTR)
        self.set_dll_folder = _function(k, "SetDllDirectoryW", boolean, wintypes.LPCWSTR)

    def enable_ctrl_c(self) -> None:
        """A parent that ignores Ctrl+C passes that on to its children; undo it before spawning."""
        self._ctrl_handler(None, False)

    def create_job(self):
        """A job whose processes end when its last handle is closed, even if we crash."""
        job = self._create_job(None, None)
        if not job:
            raise ctypes.WinError(ctypes.get_last_error())
        if not self._set_limits(job, 0x2000):  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            error = ctypes.get_last_error()
            self.close(job)
            raise ctypes.WinError(error)
        return job

    def _set_limits(self, job, flags: int) -> bool:
        limits = _ExtendedLimits()
        limits.BasicLimitInformation.LimitFlags = flags
        return bool(self._set_job(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)))

    def release(self, job) -> None:
        """Close the job and leave its processes running."""
        if self._set_limits(job, 0):  # otherwise keep the handle: closing it would end them
            self.close(job)

    def assign(self, job, process) -> bool:
        return bool(self._assign(job, process))

    def terminate_job(self, job) -> None:
        self._terminate_job(job, 1)

    def active_processes(self, job) -> int:
        found = _Accounting()
        if not self._query_job(job, 1, ctypes.byref(found), ctypes.sizeof(found), None):
            return 0
        return found.ActiveProcesses

    def job_processes(self, job) -> list[int]:
        class List(ctypes.Structure):
            _fields_ = [("assigned", wintypes.DWORD), ("listed", wintypes.DWORD), ("ids", ctypes.c_size_t * 512)]

        found = List()
        if not self._query_job(job, 3, ctypes.byref(found), ctypes.sizeof(found), None):
            return []
        return list(found.ids[:found.listed])

    def open_process(self, pid: int):
        return self._open(self.ACCESS, False, pid)

    def terminate_process(self, process) -> None:
        self._terminate(process, 1)

    def has_exited(self, process) -> bool:
        return self._wait(process, 0) == 0

    def exit_code(self, process) -> int:
        code = wintypes.DWORD()
        if not self._exit_code(process, ctypes.byref(code)):
            return 1
        return ctypes.c_int32(code.value).value  # the signal carries a signed 32 bit number

    def _created(self, process) -> int:
        times = [wintypes.FILETIME() for _ in range(4)]
        if not self._times(process, *map(ctypes.byref, times)):
            return 0
        return times[0].dwHighDateTime << 32 | times[0].dwLowDateTime

    def _processes(self) -> list[tuple[int, int]]:
        """(pid, parent pid) of every process."""
        snapshot = self._snapshot(0x2, 0)
        entry = _ProcessEntry(dwSize=ctypes.sizeof(_ProcessEntry))
        found, more = [], self._first(snapshot, ctypes.byref(entry))
        while more:
            found.append((entry.th32ProcessID, entry.th32ParentProcessID))
            more = self._next(snapshot, ctypes.byref(entry))
        self.close(snapshot)
        return found

    def adopt_descendants(self, job, pid: int, process) -> None:
        """Put in the job the children started before the shell was in it.

        The Git Bash launcher starts its real bash at once, sometimes faster than the
        assignment. A child is recognised by its parent *and* by being younger than it, so a
        reused process number cannot bring a stranger in.
        """
        parents = {pid: self._created(process)}
        opened = []
        try:
            added = True
            while added:
                added = False
                for child, parent in self._processes():
                    if parent not in parents or child in parents:
                        continue
                    handle = self.open_process(child)
                    if not handle:
                        continue
                    opened.append(handle)  # held until the end so the number stays taken
                    created = self._created(handle)
                    if created < parents[parent]:
                        continue
                    inside = wintypes.BOOL()
                    self._in_job(handle, job, ctypes.byref(inside))
                    # A child that cannot be contained is stopped, not left loose.
                    if not inside and not self.assign(job, handle) and not self.has_exited(handle):
                        self.terminate_process(handle)
                    parents[child] = created
                    added = True
        finally:
            for handle in opened:
                self.close(handle)


win32 = _Win32()


@contextlib.contextmanager
def _default_dll_folder():
    """A packaged application points the DLL search at its own folder, and processes started
    by it inherit that: give them the normal search, then put ours back."""
    if not getattr(sys, "frozen", False):
        yield
        return
    buffer = ctypes.create_unicode_buffer(32768)
    length = win32.get_dll_folder(len(buffer), buffer)
    win32.set_dll_folder(None)
    try:
        yield
    finally:
        if length:
            win32.set_dll_folder(buffer.value)


# --- sessions -----------------------------------------------------------------------------


class _Session:
    def __init__(self, sid: str, pty, process, job, has_command: bool):
        self.sid = sid
        self.pty = pty  # None once the output has been read to the end
        self.process = process
        self.job = job  # None once the session has been stopped
        self.has_command = has_command
        self.running = True
        self.muted = False
        self.lock = threading.Lock()  # guards pty
        self.thread: threading.Thread | None = None


class TerminalManager:
    """``on_output`` and ``on_exit`` are called from reader threads."""

    def __init__(self, on_output: Callable[[str, str], None], on_exit: Callable[[str, int], None]):
        self._on_output = on_output
        self._on_exit = on_exit
        self._sessions: dict[str, _Session] = {}
        self._threads: dict[threading.Thread, _Session] = {}
        self._lock = threading.Lock()
        self._samples: dict[str, tuple[float, int]] = {}  # sid -> (when, processor time)

    def start(self, sid: str, shell: str, cwd: str, command: str = "", cols: int = 80,
              rows: int = 24) -> None:
        program, arguments = build_cmdline(shell, command)
        if not cwd or not os.path.isdir(cwd):
            raise TerminalError("cwd_missing", cwd)
        folder = os.path.abspath(cwd)
        if shell == "CMD" and folder.startswith("\\\\"):  # it would run in C:\\Windows instead
            raise TerminalError("cwd_unc", cwd)
        self.kill(sid)
        session = self._spawn(sid, shell, program, arguments, folder, command,
                              max(cols, 2), max(rows, 1))
        session.thread = threading.Thread(target=self._read, args=(session,), daemon=True)
        with self._lock:
            self._sessions[sid] = session
            self._threads[session.thread] = session
        session.thread.start()

    def _spawn(self, sid, shell, program, arguments, cwd, command, cols, rows) -> _Session:
        job = process = pty = None
        try:
            job = win32.create_job()
            pty = winpty.PTY(cols, rows, backend=winpty.Backend.ConPTY)
            win32.enable_ctrl_c()
            with _default_dll_folder():
                pty.spawn(program, cmdline=arguments, cwd=cwd, env=_environment(shell, command, cwd))
            # The PTY holds a handle of its own, so this number is still the shell's.
            process = win32.open_process(pty.pid)
            if not process:
                raise ctypes.WinError(ctypes.get_last_error())
            # A process that has already ended cannot be assigned, and needs no containing.
            if not win32.assign(job, process) and not win32.has_exited(process):
                win32.terminate_process(process)
                raise OSError("the process could not be put in a job")
            win32.adopt_descendants(job, pty.pid, process)
            return _Session(sid, pty, process, job, bool(command))
        except Exception as error:
            for handle in (process, job):
                if handle:
                    win32.close(handle)
            del pty  # closing the pseudo console ends whatever is attached to it
            raise TerminalError("start_failed", str(error)) from error

    def _read(self, session: _Session) -> None:
        exited_at = last_data = 0.0
        while True:
            data, eof = self._read_available(session)
            now = time.monotonic()
            if data:
                last_data = now
                if not session.muted:
                    self._on_output(session.sid, data)
            if not exited_at and win32.has_exited(session.process):
                exited_at = now
            if exited_at:
                if not data and (eof or now - max(exited_at, last_data) >= _DRAIN_IDLE):
                    break
                # Output still queued is read to the end; only a child that outlived the
                # shell and keeps printing is cut off.
                if now - exited_at >= _DRAIN_LIMIT and self._has_processes(session):
                    break
            if len(data) < 4096:
                time.sleep(_GATHER if data else _POLL)
        code = win32.exit_code(session.process)
        with session.lock:
            self._end(session)  # the shell is gone: nothing left in the job is stopped
            session.pty = None
            win32.close(session.process)
            session.process = None
        with self._lock:
            session.running = False
            if self._sessions.get(session.sid) is session:
                del self._sessions[session.sid]
            self._threads.pop(session.thread, None)
        if not session.muted:
            self._on_exit(session.sid, code)

    @staticmethod
    def _read_available(session: _Session) -> tuple[str, bool]:
        """What can be read without waiting, and whether the output is over."""
        parts, size = [], 0
        deadline = time.monotonic() + _BATCH_SECONDS
        with session.lock:
            try:
                while size < _BATCH_CHARS and (data := session.pty.read(blocking=False)):
                    parts.append(data)
                    size += len(data)
                    if time.monotonic() >= deadline:
                        break
                eof = not parts and session.pty.iseof()
            except Exception:  # the pseudo console was closed under us
                eof = True
        return "".join(parts), eof

    @staticmethod
    def _has_processes(session: _Session) -> bool:
        with session.lock:  # no job: stopped, only its last output is being read
            return session.job is None or win32.active_processes(session.job) > 0

    def _call(self, sid: str, action: Callable) -> None:
        session = self._sessions.get(sid)
        if session is None:
            return
        with session.lock:
            if session.pty is None:
                return
            try:
                action(session.pty)
            except Exception:  # the process ended between the check and the call
                pass

    def write(self, sid: str, data: str) -> None:
        self._call(sid, lambda pty: pty.write(data))

    def resize(self, sid: str, cols: int, rows: int) -> None:
        if cols > 0 and rows > 0:
            self._call(sid, lambda pty: pty.set_size(cols, rows))

    def kill(self, sid: str) -> None:
        """Stop a running session and everything it started. A finished one is left alone."""
        with self._lock:
            session = self._sessions.pop(sid, None)
            if session is None:
                return
            session.running = False
        with session.lock:
            self._end(session)

    @staticmethod
    def _end(session: _Session) -> None:
        """Give up the job (``session.lock`` held): terminate it only if the shell still runs."""
        if session.job is None:
            return
        if session.process is not None and not win32.has_exited(session.process):
            win32.terminate_job(session.job)
            win32.close(session.job)
        else:
            win32.release(session.job)
        session.job = None

    def kill_all(self) -> None:
        """Stop every session. No callback is made after this returns."""
        with self._lock:
            readers = list(self._threads.items())
            sids = list(self._sessions)
        for _, session in readers:
            session.muted = True
        for sid in sids:
            self.kill(sid)
        for thread, _ in readers:
            thread.join(timeout=2)

    def pids(self, sid: str) -> list[int]:
        """Processes of a session that has not been stopped."""
        with self._lock:
            session = self._sessions.get(sid)
        if session is None or session.job is None:
            return []
        return win32.job_processes(session.job)

    def owner_of(self, pid: int) -> str | None:
        """The session that started this process, if any did."""
        with self._lock:
            sids = list(self._sessions)
        return next((sid for sid in sids if pid in self.pids(sid)), None)

    def stats(self) -> dict[str, dict]:
        """``{sid: {cpu, mem}}`` of the running commands: percent of the computer since the last
        call, and bytes of memory."""
        with self._lock:
            sids = [sid for sid, s in self._sessions.items() if s.has_command and s.running]
        result, samples, now = {}, {}, time.monotonic()
        for sid in sids:
            used = [found for found in map(ports.usage, self.pids(sid)) if found]
            if not used:
                continue
            spent = sum(time_ for time_, _ in used)
            before = self._samples.get(sid)
            cpu = 0.0
            if before and now > before[0]:
                cpu = max(0, spent - before[1]) / 1e7 / (now - before[0]) / (os.cpu_count() or 1) * 100
            samples[sid] = (now, spent)
            result[sid] = {"cpu": round(min(cpu, 100), 1), "mem": sum(memory for _, memory in used)}
        self._samples = samples
        return result

    def running_count(self) -> int:
        with self._lock:
            return sum(s.running and s.has_command for s in self._sessions.values())

    def available_shells(self) -> list[str]:
        return [shell for shell in SHELLS if find_shell(shell)]
