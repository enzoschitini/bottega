"""Claude Code agents: one ``claude -p`` process each, speaking stream-json on its pipes.

``AgentManager`` turns the messages of the CLI into the small events the interface draws:

``{"type": "text", "text"}``, ``{"type": "tool", "name", "detail"}``,
``{"type": "change", "file", "lines": [[sign, text]]}``, ``{"type": "ask", "request", "name", "detail"}``,
``{"type": "unask", "request"}``, ``{"type": "done", "ok"}``, ``{"type": "exit", "code", "error"}``,
``{"type": "models", "models": [{"value", "name", "efforts"}]}``, ``{"type": "mode", "mode"}``,
``{"type": "usage", "five": {"percent", "resets"} | None, "week": ...}``,
``{"type": "session", "id"}`` (to resume it later), ``{"type": "context", "percent"}``, ``{"type": "compacted"}``, ``{"type": "refused", "key", "error"}``.

The input of a tool waiting for permission stays here: the page only says yes or no.
Every agent lives in its own Job Object, so closing one ends what it started and nothing else.
"""

import base64
import binascii
import collections
import difflib
import json
import os
import re
import shutil
import subprocess
import threading
from collections.abc import Callable

from bottega.core.terminal import win32

ARGUMENTS = [
    "-p",
    "--input-format", "stream-json",
    "--output-format", "stream-json",
    "--verbose",
    "--permission-mode", "manual",
    "--permission-prompt-tool", "stdio",
    "--disallowed-tools=AskUserQuestion",  # it needs a form the app does not have
]
# What the CLI calls each mode. "bypassPermissions" is left out on purpose: nothing would ask.
MODES = {"manual": "default", "acceptEdits": "acceptEdits", "plan": "plan", "auto": "auto"}
EFFORTS = ("low", "medium", "high", "xhigh", "max")
IMAGE_TYPES = ("image/png", "image/jpeg", "image/gif", "image/webp")
IMAGE_LIMIT = 5 * 1024 * 1024
_DIFF_LIMIT = 400  # lines of one change
_EDITS = ("Edit", "MultiEdit", "Write")
# Not worth offering after "@", and often huge.
_SKIPPED = {".git", "node_modules", ".venv", "venv", "__pycache__", ".cache", "dist", "build", ".next", "target"}
_SCAN_LIMIT = 20000  # files looked at; this runs while the user types


class AgentError(Exception):
    """``code`` is one of the error codes of the bridge, also a translation key."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def find_claude() -> list[str]:
    path = shutil.which("claude")
    return [path] if path else []


def _image_block(url: str) -> dict:
    head, _, data = url.partition(",")
    media = head.removeprefix("data:").removesuffix(";base64")
    if media not in IMAGE_TYPES or head != f"data:{media};base64":
        raise AgentError("image_invalid")
    try:
        size = len(base64.b64decode(data, validate=True))
    except binascii.Error:
        raise AgentError("image_invalid") from None
    if not 0 < size <= IMAGE_LIMIT:
        raise AgentError("image_invalid")
    return {"type": "image", "source": {"type": "base64", "media_type": media, "data": data}}


def _relative(path: str, cwd: str) -> str:
    try:
        relative = os.path.relpath(path, cwd) if os.path.isabs(path) else path
    except ValueError:  # another drive
        return path
    return path if relative.startswith("..") else relative


def _detail(tool: dict, cwd: str) -> str:
    if path := tool.get("file_path"):
        return _relative(str(path), cwd)
    for key in ("plan", "command", "pattern", "url", "description"):
        if tool.get(key):
            return str(tool[key])
    return json.dumps(tool, ensure_ascii=False)[:200]


def _diff(name: str, tool: dict) -> list[list[str]]:
    if name == "Write":
        lines = [["+", line] for line in str(tool.get("content", "")).splitlines()]
    else:
        lines = []
        for edit in tool.get("edits") or [tool]:
            old = str(edit.get("old_string", "")).splitlines()
            new = str(edit.get("new_string", "")).splitlines()
            lines += [[line[0], line[2:]] for line in difflib.ndiff(old, new) if line[0] != "?"]
    return lines[:_DIFF_LIMIT]


def _window(limit) -> dict | None:
    if not isinstance(limit, dict) or not isinstance(limit.get("utilization"), (int, float)):
        return None
    return {"percent": limit["utilization"], "resets": limit.get("resets_at")}


def find_files(folder: str, query: str, limit: int = 8) -> list[str]:
    """Files under ``folder`` whose path contains ``query``, as "/" paths; matches by name come first."""
    if not folder or not os.path.isdir(folder):
        return []
    query = query.lower().replace("\\", "/")
    found, scanned = [], 0
    for root, folders, names in os.walk(folder):
        folders[:] = sorted(name for name in folders if name not in _SKIPPED)
        for name in sorted(names):
            path = os.path.relpath(os.path.join(root, name), folder).replace("\\", "/")
            if query in path.lower():
                lower = name.lower()
                rank = 0 if lower.startswith(query) else 1 if query in lower else 2
                found.append((rank, path.count("/"), len(path), path))
        scanned += len(names)
        if scanned >= _SCAN_LIMIT:
            break
    return [entry[-1] for entry in sorted(found)[:limit]]


class _Agent:
    def __init__(self, process: subprocess.Popen, job, handle, cwd: str):
        self.process, self.job, self.handle, self.cwd = process, job, handle, cwd
        self.write_lock = threading.Lock()
        self.tools: dict[str, tuple[str, dict]] = {}  # file edits waiting for their result
        self.asks: dict[str, dict] = {}  # request id -> input of the tool
        self.errors: collections.deque[str] = collections.deque(maxlen=20)
        self.busy = False
        self.muted = False

    def write(self, message: dict) -> None:
        try:
            with self.write_lock:
                self.process.stdin.write((json.dumps(message) + "\n").encode("utf-8"))
                self.process.stdin.flush()
        except (OSError, ValueError):
            raise AgentError("agent_gone") from None


class AgentManager:
    """``on_event(aid, event)`` is called from reader threads."""

    def __init__(self, on_event: Callable[[str, dict], None], command: list[str] | None = None):
        self.on_event = on_event
        self.command = command  # None: the ``claude`` of the PATH, looked up at each start
        self._agents: dict[str, _Agent] = {}
        self._lock = threading.Lock()

    def start(self, aid: str, cwd: str, session: str = "") -> None:
        """``session``: the conversation of an earlier run, to go on with it."""
        command = find_claude() if self.command is None else self.command
        if not command:
            raise AgentError("agent_missing")
        if not cwd or not os.path.isdir(cwd):
            raise AgentError("cwd_missing")
        # Set when the app itself was opened from inside Claude Code.
        env = {key: value for key, value in os.environ.items() if key not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
        try:
            process = subprocess.Popen(
                [*command, *ARGUMENTS, *(["--resume", session] if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*", session) else [])], cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError:
            raise AgentError("start_failed") from None
        job = win32.create_job()
        handle = win32.open_process(process.pid)
        win32.assign(job, handle)
        win32.adopt_descendants(job, process.pid, handle)
        agent = _Agent(process, job, handle, cwd)
        with self._lock:
            self._agents[aid] = agent
        errors = threading.Thread(target=self._read_errors, args=(agent,), daemon=True)
        errors.start()
        threading.Thread(target=self._read, args=(aid, agent, errors), daemon=True).start()
        agent.write({"type": "control_request", "request_id": "init",
                     "request": {"subtype": "initialize", "hooks": None}})

    def send(self, aid: str, text: str, images: list[str] | tuple = ()) -> None:
        agent = self._get(aid)
        content = [_image_block(url) for url in images]
        if text:
            content.append({"type": "text", "text": text})
        agent.busy = True
        agent.write({"type": "user", "message": {"role": "user", "content": content},
                     "parent_tool_use_id": None, "session_id": "default"})

    def configure(self, aid: str, key: str, value: str) -> None:
        """Change the permission mode, the model or the effort of a running agent."""
        agent = self._get(aid)
        if key == "mode" and value in MODES:
            body = {"subtype": "set_permission_mode", "mode": MODES[value]}
        elif key == "model" and value:
            body = {"subtype": "set_model", "model": value}
        elif key == "effort" and value in EFFORTS:
            body = {"subtype": "apply_flag_settings", "settings": {"effortLevel": value}}
        else:
            raise AgentError("setting_invalid")
        agent.write({"type": "control_request", "request_id": f"set:{key}", "request": body})

    @staticmethod
    def _ask_usage(agent: _Agent) -> None:
        for subtype in ("get_usage", "get_context_usage"):
            agent.write({"type": "control_request", "request_id": subtype, "request": {"subtype": subtype}})

    def answer(self, aid: str, request: str, allow: bool) -> None:
        agent = self._get(aid)
        tool = agent.asks.pop(request, None)
        if tool is None:
            return
        response = ({"behavior": "allow", "updatedInput": tool} if allow
                    else {"behavior": "deny", "message": "The user denied this action."})
        agent.write({"type": "control_response",
                     "response": {"subtype": "success", "request_id": request, "response": response}})

    def interrupt(self, aid: str) -> None:
        agent = self._get(aid)
        agent.asks.clear()
        agent.write({"type": "control_request", "request_id": "interrupt", "request": {"subtype": "interrupt"}})

    def close(self, aid: str) -> None:
        """End the agent and everything it started. Nothing more is reported about it."""
        with self._lock:
            agent = self._agents.pop(aid, None)
        if agent is None:
            return
        agent.muted = True
        win32.terminate_job(agent.job)
        win32.close(agent.job)
        win32.close(agent.handle)
        try:
            agent.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            agent.process.kill()

    def kill_all(self) -> None:
        with self._lock:
            ids = list(self._agents)
        for aid in ids:
            self.close(aid)

    def running_count(self) -> int:
        """Agents in the middle of a turn, including those waiting for permission."""
        with self._lock:
            return sum(agent.busy for agent in self._agents.values())

    def _get(self, aid: str) -> _Agent:
        with self._lock:
            agent = self._agents.get(aid)
        if agent is None:
            raise AgentError("agent_gone")
        return agent

    def _emit(self, aid: str, agent: _Agent, **event) -> None:
        if not agent.muted:
            self.on_event(aid, event)

    @staticmethod
    def _read_errors(agent: _Agent) -> None:
        for line in agent.process.stderr:
            agent.errors.append(line.decode("utf-8", "replace").rstrip())

    def _read(self, aid: str, agent: _Agent, errors: threading.Thread) -> None:
        for line in agent.process.stdout:
            try:
                self._handle(aid, agent, json.loads(line))
            except (ValueError, KeyError, TypeError, AttributeError, AgentError):
                continue  # a line that is not a message we know
        code = agent.process.wait()
        errors.join(timeout=2)
        agent.busy = False
        with self._lock:
            if self._agents.get(aid) is not agent:
                return  # closed by us
            del self._agents[aid]
        win32.release(agent.job)
        win32.close(agent.handle)
        self._emit(aid, agent, type="exit", code=code, error="\n".join(agent.errors))

    def _handle(self, aid: str, agent: _Agent, message: dict) -> None:
        kind = message["type"]
        if kind == "assistant":
            for block in message["message"]["content"]:
                if block["type"] == "text" and block["text"].strip():
                    self._emit(aid, agent, type="text", text=block["text"])
                elif block["type"] == "tool_use":
                    if block["name"] in _EDITS:
                        agent.tools[block["id"]] = (block["name"], block["input"])
                    self._emit(aid, agent, type="tool", name=block["name"], detail=_detail(block["input"], agent.cwd))
        elif kind == "user":
            content = message["message"]["content"]
            for block in content if isinstance(content, list) else []:
                if block.get("type") != "tool_result":
                    continue
                edit = agent.tools.pop(block["tool_use_id"], None)
                if edit and not block.get("is_error"):
                    name, tool = edit
                    self._emit(aid, agent, type="change", file=_relative(str(tool["file_path"]), agent.cwd),
                               lines=_diff(name, tool))
        elif kind == "result":
            agent.busy = False
            agent.asks.clear()
            self._emit(aid, agent, type="done", ok=not message.get("is_error"))
            self._ask_usage(agent)
        elif kind == "control_response":
            self._response(aid, agent, message["response"])
        elif kind == "system" and message.get("subtype") == "init":
            self._emit(aid, agent, type="session", id=message["session_id"])
        elif kind == "system" and message.get("subtype") == "compact_boundary":
            self._emit(aid, agent, type="compacted")
        elif kind == "system" and message.get("subtype") == "status" and message.get("permissionMode"):
            mode = message["permissionMode"]
            self._emit(aid, agent, type="mode", mode="manual" if mode == "default" else mode)
        elif kind == "control_request":
            self._control(aid, agent, message["request_id"], message["request"])
        elif kind == "control_cancel_request":
            agent.asks.pop(message["request_id"], None)
            self._emit(aid, agent, type="unask", request=message["request_id"])

    def _response(self, aid: str, agent: _Agent, response: dict) -> None:
        request = response["request_id"]
        if response["subtype"] != "success":
            if request.startswith("set:"):
                self._emit(aid, agent, type="refused", key=request[4:], error=str(response.get("error", "")))
            return
        body = response.get("response") or {}
        if request == "init":
            if models := [{"value": m["value"], "name": m.get("displayName") or m["value"],
                           "efforts": m.get("supportedEffortLevels") or []} for m in body.get("models", [])]:
                self._emit(aid, agent, type="models", models=models)
            self._ask_usage(agent)
        elif request == "get_usage":
            limits = body.get("rate_limits") or {}
            five, week = _window(limits.get("five_hour")), _window(limits.get("seven_day"))
            if five or week:
                self._emit(aid, agent, type="usage", five=five, week=week)
        elif request == "get_context_usage" and isinstance(body.get("percentage"), (int, float)):
            self._emit(aid, agent, type="context", percent=body["percentage"])

    def _control(self, aid: str, agent: _Agent, request: str, body: dict) -> None:
        if body["subtype"] != "can_use_tool":
            agent.write({"type": "control_response",
                         "response": {"subtype": "error", "request_id": request, "error": "unsupported"}})
            return
        agent.asks[request] = body["input"]
        self._emit(aid, agent, type="ask", request=request, name=body["tool_name"],
                   detail=_detail(body["input"], agent.cwd))
