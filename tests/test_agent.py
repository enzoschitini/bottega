"""AgentManager against the fake CLI."""

import base64
import sys
from pathlib import Path

import pytest

from bottega.core.agent import AgentError, AgentManager

from helpers import wait_until

FAKE = [sys.executable, str(Path(__file__).with_name("fake_claude.py"))]
PNG = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n").decode()


@pytest.fixture
def events():
    return []


@pytest.fixture
def manager(events):
    manager = AgentManager(lambda aid, event: events.append(event), FAKE)
    yield manager
    manager.kill_all()


def of(events, kind):
    return [event for event in events if event["type"] == kind]


def wait(events, kind):
    assert wait_until(lambda: of(events, kind)), events
    return of(events, kind)[0]


def test_answers_with_text_and_images(manager, events, tmp_path):
    manager.start("a", str(tmp_path))
    manager.send("a", "hello", [PNG, PNG])
    assert wait(events, "done")["ok"]
    assert of(events, "text")[0]["text"] == "heard: hello (2 images)"
    assert manager.running_count() == 0


def test_allowed_edit_is_listed_as_a_change(manager, events, tmp_path):
    manager.start("a", str(tmp_path))
    manager.send("a", "edit")
    ask = wait(events, "ask")
    assert (ask["name"], ask["detail"]) == ("Edit", "a.txt")
    assert manager.running_count() == 1
    assert not of(events, "change")
    manager.answer("a", ask["request"], True)
    wait(events, "done")
    assert of(events, "change")[0] == {"type": "change", "file": "a.txt",
                                       "lines": [[" ", "one"], ["-", "two"], ["+", "TWO"]]}


def test_denied_edit_changes_nothing(manager, events, tmp_path):
    manager.start("a", str(tmp_path))
    manager.send("a", "edit")
    manager.answer("a", wait(events, "ask")["request"], False)
    wait(events, "done")
    assert not of(events, "change")
    assert of(events, "text")[0]["text"] == "not edited"


def test_interrupt_ends_the_turn_and_keeps_the_agent(manager, events, tmp_path):
    manager.start("a", str(tmp_path))
    manager.send("a", "slow")
    wait(events, "text")
    manager.interrupt("a")
    assert not wait(events, "done")["ok"]
    events.clear()
    manager.send("a", "again")
    wait(events, "done")


def test_exit_is_reported_with_the_error(manager, events, tmp_path):
    manager.start("a", str(tmp_path))
    manager.send("a", "die")
    event = wait(events, "exit")
    assert event["code"] == 3 and "boom" in event["error"]
    assert manager.running_count() == 0
    with pytest.raises(AgentError, match="agent_gone"):
        manager.send("a", "hello")


def test_close_reports_nothing(manager, events, tmp_path):
    manager.start("a", str(tmp_path))
    manager.send("a", "slow")
    wait(events, "text")
    manager.close("a")
    assert not of(events, "exit") and manager.running_count() == 0


@pytest.mark.parametrize("image", ["data:text/html;base64,AA==", "file:///c:/x.png", "data:image/png;base64,###"])
def test_only_images_are_sent(manager, tmp_path, image):
    manager.start("a", str(tmp_path))
    with pytest.raises(AgentError, match="image_invalid"):
        manager.send("a", "hi", [image])


def test_start_errors(tmp_path):
    with pytest.raises(AgentError, match="cwd_missing"):
        AgentManager(print, FAKE).start("a", str(tmp_path / "nowhere"))
    with pytest.raises(AgentError, match="agent_missing"):
        AgentManager(print, []).start("a", str(tmp_path))


def test_the_real_command_always_asks_before_acting():
    from bottega.core.agent import ARGUMENTS
    assert ARGUMENTS[ARGUMENTS.index("--permission-mode") + 1] == "manual"
    assert ARGUMENTS[ARGUMENTS.index("--permission-prompt-tool") + 1] == "stdio"


def test_reports_models_and_usage(manager, events, tmp_path):
    manager.start("a", str(tmp_path))
    assert wait(events, "usage")["five"]["percent"] == 42
    assert wait(events, "context")["percent"] == 12
    assert of(events, "models")[0]["models"][1] == {"value": "opus", "name": "Opus", "efforts": ["high", "max"]}


def test_settings_are_sent_in_the_words_of_the_cli(manager, events, tmp_path):
    manager.start("a", str(tmp_path))
    for key, value in (("mode", "manual"), ("model", "opus"), ("effort", "max")):
        manager.configure("a", key, value)
    assert wait_until(lambda: len(of(events, "text")) == 3), events
    said = " ".join(event["text"] for event in of(events, "text"))
    assert '"mode": "default"' in said and '"model": "opus"' in said and '"effortLevel": "max"' in said
    with pytest.raises(AgentError, match="setting_invalid"):
        manager.configure("a", "mode", "bypassPermissions")


def test_files_offered_after_at(tmp_path):
    from bottega.core.agent import find_files
    for path in ("auth.py", "app/auth.py", "app/oauth.py", "auth_notes/x.md", "node_modules/auth.js"):
        (tmp_path / path).parent.mkdir(exist_ok=True)
        (tmp_path / path).write_text("")
    assert find_files(str(tmp_path), "auth") == ["auth.py", "app/auth.py", "app/oauth.py", "auth_notes/x.md"]
    assert find_files(str(tmp_path), "nothing") == [] == find_files("", "a")
