"""The agents screens, with the fake CLI behind the real bridge."""

import json

import pytest
from PySide6.QtGui import QColor, QImage
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWidgets import QApplication

from helpers import wait_until
from test_agent import FAKE


@pytest.fixture
def seeded(page, js, tmp_path):
    page.bridges["agent"].manager.command = FAKE
    data = [{"id": "p", "name": "Shop", "path": str(tmp_path), "base": "", "open": True,
             "folders": [], "commands": [], "requests": []}]
    js("window.confirm = () => true")
    js(f"state.data.projects = {json.dumps(data)}; render()")
    return js


def until(js, script, timeout=15):
    assert wait_until(lambda: js(script), timeout), js("document.body.innerText")


def start(js, task):
    js(f"""newAgent('p'); const f = $('agDialog').querySelector('form');
        f.querySelector('textarea').value = {json.dumps(task)}; f.requestSubmit()""")
    until(js, "agents.length === 1 && !!document.querySelector('.agent .ag-head')")


def test_home_lists_processes_then_agents_then_metrics(seeded):
    assert seeded("[...document.querySelectorAll('#home .switch button')].map(b => b.textContent)") == [
        "Processes", "Agents", "Metrics"]


def test_permission_change_and_review(seeded):
    start(seeded, "please edit")
    until(seeded, "agents[0].status === 'waiting'")
    assert "a.txt" in seeded("document.querySelector('.ag-ask').textContent")
    assert seeded("$('agButton').querySelector('b').textContent") == "1"
    seeded("document.querySelector('.ag-ask .solid').click()")
    until(seeded, "agents[0].status === 'review'")
    seeded("agents[0].pane = 'diff'; render()")
    assert seeded("[...document.querySelectorAll('.ag-line')].map(n => n.textContent)") == [
        "  one", "- two", "+ TWO"]
    assert seeded("document.querySelector('#tree .ag-row .label span').textContent") == "please edit"


def test_board_stop_and_remove(seeded):
    start(seeded, "slow work")
    until(seeded, "agents[0].lines.some(line => line[1] === 'thinking')")
    seeded("actions.stop()")
    until(seeded, "agents[0].status === 'stopped'")
    seeded("go(null); prefs().view = 'agents'; render()")
    assert seeded("document.querySelectorAll('.ag-col.closed .ag-card').length") == 1
    seeded("removeAgent(agents[0]); render()")
    assert seeded("agents.length + tabs.length") == 0


def test_removing_the_project_ends_its_agents(seeded, page):
    start(seeded, "slow work")
    seeded("state.data.projects = []; render()")
    assert seeded("agents.length + tabs.length") == 0
    assert wait_until(lambda: page.bridges["agent"].manager.running_count() == 0)


def test_ctrl_v_attaches_the_print_and_it_is_sent(seeded, page):
    start(seeded, "hello")
    until(seeded, "agents[0].status === 'review'")
    image = QImage(40, 30, QImage.Format.Format_RGB32)
    image.fill(QColor("red"))
    QApplication.clipboard().setImage(image)
    seeded("document.querySelector('.ag-reply input').focus()")
    page.setFocus()
    page.page().triggerAction(QWebEnginePage.WebAction.Paste)
    until(seeded, "document.querySelectorAll('.ag-composer .ag-shot').length === 1")
    seeded("document.querySelector('.ag-reply .solid').click()")
    until(seeded, "agents[0].lines.some(line => line[1] === 'heard:  (1 images)')")
    assert seeded("document.querySelectorAll('.ag-body .ag-shot').length") == 1


def test_dropped_images_are_attached(seeded):
    start(seeded, "hello")
    seeded("""const data = new DataTransfer();
        for (const name of ['a.png', 'b.png']) data.items.add(new File([new Uint8Array([137, 80])], name, { type: 'image/png' }));
        document.querySelector('.agent').dispatchEvent(new DragEvent('drop', { dataTransfer: data, bubbles: true, cancelable: true }))""")
    until(seeded, "document.querySelectorAll('.ag-composer .ag-shot').length === 2")


def test_missing_cli_is_explained_and_nothing_is_created(seeded, page):
    page.bridges["agent"].manager.command = []
    seeded("""newAgent('p'); const f = $('agDialog').querySelector('form');
        f.querySelector('textarea').value = 'x'; f.requestSubmit()""")
    until(seeded, "!$('notice').hidden")
    assert seeded("agents.length + tabs.length") == 0


def test_settings_usage_compact_and_a_short_window(seeded, page):
    start(seeded, "hello")
    until(seeded, "agents[0].status === 'review' && document.querySelectorAll('.ag-meter').length === 3")
    seeded("""const s = document.querySelector('.ag-tools select'); s.value = 'plan'; s.dispatchEvent(new Event('change'))""")
    until(seeded, "agents[0].lines.some(line => String(line[1]).includes('set_permission_mode'))")
    seeded("document.querySelector('.ag-tools button').click()")
    until(seeded, "agents[0].lines.some(line => line[1] === '> /compact')")
    page.resize(1100, 480)
    seeded("newAgent('p')")
    until(seeded, "innerHeight < 500")
    assert seeded("""const d = $('agDialog'); d.scrollTop = 9999;
        const ok = d.querySelector('.primary').getBoundingClientRect();
        ok.bottom <= innerHeight && getComputedStyle(d).scrollbarWidth === 'none'""")


def test_at_offers_files_and_enter_picks_one(seeded, tmp_path):
    (tmp_path / "my notes.md").write_text("")
    start(seeded, "hello")
    until(seeded, "agents[0].status === 'review'")
    seeded("""const i = document.querySelector('.ag-reply input'); i.focus(); i.value = 'read @note';
        i.dispatchEvent(new Event('input'))""")
    until(seeded, "document.querySelectorAll('.ag-reply .ag-files button').length === 1")
    seeded("""document.querySelector('.ag-reply input').dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', cancelable: true}))""")
    assert seeded("[document.querySelector('.ag-reply input').value, agents[0].lines.length]") == ['read @"my notes.md" ', 2]


def test_agents_come_back_after_reopening_and_resume_only_when_told(seeded, page, reload):
    start(seeded, "hello")
    until(seeded, "agents[0].status === 'review'")
    seeded("flushSave()")
    seeded("saveAgents()")
    page.bridges["agent"].manager.kill_all()
    reload()
    assert seeded("[agents.length, agents[0].title, agents[0].status, agents[0].live]") == [1, "hello", "review", False]
    assert page.bridges["agent"].manager.running_count() == 0
    page.bridges["agent"].manager.command = FAKE
    seeded("say(agents[0], 'again')")
    until(seeded, "agents[0].lines.some(line => line[1] === 'heard: again (0 images) resumed fake')")


def test_new_agent_takes_the_defaults_and_may_start_without_a_message(seeded):
    seeded("""openSettings();
        for (const [name, value] of [['agentMode', 'acceptEdits'], ['agentModel', 'opus'], ['agentEffort', 'max']]) {
          const field = $('setForm').elements[name]; field.value = value; field.dispatchEvent(new Event('change', { bubbles: true })); }
        closeSettings()""")
    seeded("newAgent('p')")
    assert seeded("[...$('agDialog').querySelectorAll('.ag-options select')].map(s => s.value)") == ["acceptEdits", "opus", "max"]
    seeded("$('agDialog').querySelector('form').requestSubmit()")
    until(seeded, "agents.length === 1 && agents[0].status === 'idle' && agents[0].lines.some(line => String(line[1]).includes('effortLevel'))")
    assert seeded("[agents[0].mode, agents[0].model, agents[0].effort, agents[0].lines.filter(line => line[0] === 'info').length]") == [
        "acceptEdits", "opus", "max", 0]
    seeded("say(agents[0], 'fix the login')")
    until(seeded, "agents[0].status === 'review' && agents[0].title === 'fix the login'")


def test_answers_are_shown_as_markdown_and_never_as_markup(seeded):
    text = "## Title\n\n- **one** and `two`\n  1. deeper\n\n```py\nx = 1\n```\n| a | b |\n|---|---|\n| 1 | 2 |\n<img src=x onerror=alert(1)>"
    seeded(f"window.box = markdown({json.dumps(text)})")
    assert seeded("[...box.querySelectorAll('h4, strong, li code, ol li, pre code, td')].map(n => n.textContent)") == [
        "Title", "one", "two", "deeper", "x = 1", "1", "2"]
    assert seeded("box.querySelector('img') === null && box.textContent.includes('<img')")


def test_finishing_tells_the_user(seeded, page, monkeypatch):
    told = []
    monkeypatch.setattr(page.bridges["windowApi"].controller, "notify", lambda title, body: told.append((title, body)))
    start(seeded, "hello")
    until(seeded, "agents[0].status === 'review'")
    assert wait_until(lambda: told == [("hello", "Finished")]), told
    for name in ["chime", "bell", "pop", "soft", "none"]:
        seeded(f"state.data.settings.agentSound = '{name}'; playSound()")


def test_markdown_is_formatted_only_when_turned_on(seeded):
    start(seeded, "**bold**")
    until(seeded, "agents[0].status === 'review'")
    body = "document.querySelector('.ag-body')"
    assert seeded(f"[{body}.querySelector('strong'), {body}.textContent.includes('heard: **bold**')]") == [None, True]
    seeded("state.data.settings.agentMarkdown = 'on'; render()")
    assert seeded(f"{body}.querySelector('.md strong').textContent") == "bold"


def menu(js, label):
    js("document.querySelector('#tree .ag-row .i-more').click()")
    js(f"[...document.querySelectorAll('.menu button')].find(b => b.textContent === '{label}').click()")


def test_a_chat_in_the_side_bar_is_renamed_pinned_copied_and_deleted(seeded):
    start(seeded, "hello")
    until(seeded, "agents[0].status === 'review'")
    menu(seeded, "Rename")
    seeded("""const i = document.querySelector('#tree .ag-row input'); i.value = 'Login bug';
        i.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', cancelable: true}))""")
    assert seeded("agents[0].title") == "Login bug"
    menu(seeded, "Add to favorites")
    assert "Login bug" in seeded("$('favs').textContent")
    menu(seeded, "Duplicate")
    assert seeded("agents.map(a => [a.title, a.status, a.lines.length > 0])") == [
        ["Login bug (2)", "idle", False], ["Login bug", "review", True]]
    menu(seeded, "Delete")
    menu(seeded, "Delete")
    assert seeded("agents.length + tabs.length") == 0


def test_chats_travel_with_the_exported_file_without_their_history(seeded, data_dir, tmp_path, monkeypatch):
    from bottega import dialogs
    start(seeded, "secret conversation")
    until(seeded, "agents[0].status === 'review'")
    target = tmp_path / "export.json"
    monkeypatch.setattr(dialogs, "save_file", lambda owner, name: str(target))
    monkeypatch.setattr(dialogs, "open_file", lambda owner: str(target))
    seeded("actions.exportData()")
    assert wait_until(target.exists)
    exported = json.loads(target.read_text(encoding="utf-8"))["agents"]
    assert [(a["title"], "lines" in a) for a in exported] == [("secret conversation", False)]
    seeded("removeAgent(agents[0]); render()")
    seeded("saveAgents()")
    seeded("actions.importData()")
    until(seeded, "agents.length === 1")
    assert seeded("[agents[0].title, agents[0].status, agents[0].lines.length]") == ["secret conversation", "idle", 0]


def test_limits_share_the_row_of_the_new_agent_button(seeded):
    start(seeded, "hello")
    until(seeded, "agents[0].status === 'review' && document.querySelectorAll('.ag-meter').length === 3")
    seeded("go(null); prefs().view = 'agents'; render()")
    meter, button = seeded("""['.ag-top .ag-meter', '.ag-top .solid'].map(s => {
        const r = document.querySelector('#home ' + s).getBoundingClientRect(); return [r.top, r.bottom, r.left]; })""")
    assert button[0] <= (meter[0] + meter[1]) / 2 <= button[1]
    assert meter[2] < button[2]


def test_the_composer_is_one_box(seeded):
    start(seeded, "hello")
    assert seeded("""['.ag-mention', '.ag-attach', '.ag-tools', '.solid'].every(s =>
        document.querySelector('.ag-composer .ag-reply > ' + s))""")
