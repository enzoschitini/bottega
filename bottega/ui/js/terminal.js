/* Command, session and saved terminal tabs: one xterm.js screen per tab, fed by the `terminal` bridge.
   Used by tabs.js: startProcess(tab, command) and stopProcess(tab).

   tab.io = { term, fit, screen, sid, used, started, refocused }
     sid    the run in progress, null when nothing is running. Each run has its own, so that
            output arriving late from an earlier one is never taken for the current one.
   Stopping, restarting or closing ends a run in progress and everything it started. After a
   command has ended by itself nothing is ended any more: its background console programs
   go with it, what it opened in other windows stays open. */
let runNumber = 0;
/* for this long after the focus jumps to the prompt, an Enter was meant for the program */
const ENTER_GUARD_MS = 500;

const promptOf = (shell, cwd) => shell === "Git Bash" ? `${cwd} $` : shell === "CMD" ? `${cwd}>` : `PS ${cwd}>`;
function placeOf(tab) {
  if (tab.kind === "session") return { shell: tab.shell, cwd: tab.cwd, command: "" };
  const { item, project } = findItem(tab.id);
  /* a saved terminal is an interactive shell: whatever its data says, nothing is run */
  return { shell: item.shell, cwd: cwdOf(project, item), command: tab.kind === "terminal" ? "" : item.cmd };
}
const terminalTabs = () => tabs.filter(tab => tab.io);
const tabOfRun = sid => terminalTabs().find(tab => tab.io.sid === sid);
/* text written by the application itself, never to be read as escape sequences */
const plain = text => String(text).replace(/[\u0000-\u001f\u007f-\u009f]/g, " ");
const write = (term, data) => new Promise(done => term.write(data, done));

/* colors and font follow the settings */
function terminalOptions() {
  const style = getComputedStyle(document.documentElement);
  const css = name => style.getPropertyValue(name).trim();
  const light = state.data.settings.theme === "light";
  const foreground = css("--term-fg"), dim = css("--term-dim"), red = css("--term-err"), green = css("--term-ok"), blue = css("--term-info");
  return {
    fontFamily: css("--mono"),
    fontSize: Number(state.data.settings.size),
    /* keeps the text of programs that assume a dark screen readable on the light one */
    minimumContrastRatio: light ? 4.5 : 1,
    theme: {
      background: css("--term-bg"), foreground, cursor: foreground, cursorAccent: css("--term-bg"),
      selectionBackground: "#4a8cff55",
      red, green, blue, brightBlack: dim, brightRed: red, brightGreen: green, brightBlue: blue,
      ...(light
        ? { black: "#1d1d1f", yellow: "#8a6100", magenta: "#8b3fa8", cyan: "#0e7490", white: "#66666d",
            brightYellow: "#8a6100", brightMagenta: "#8b3fa8", brightCyan: "#0e7490", brightWhite: "#1d1d1f" }
        : { black: "#2a2a2d", yellow: "#e5c07b", magenta: "#d19bea", cyan: "#62d0d9", white: "#dcdce0",
            brightYellow: "#f4d58d", brightMagenta: "#e2b6f5", brightCyan: "#8be4ec", brightWhite: "#ffffff" }),
    },
  };
}

/* Ctrl+C copies when there is a selection; Ctrl+V pastes. In both cases returning false
   leaves the key to the browser, whose copy and paste events xterm handles. */
function clipboardKeys(term, event) {
  /* a held Enter must not answer the questions of the program it has just started */
  if (event.key === "Enter" && event.repeat && event.type !== "keyup") {
    event.preventDefault();
    return false;
  }
  if (event.type !== "keydown" || !event.ctrlKey || event.altKey) return true;
  if (event.code === "KeyV") return false;
  if (event.code === "KeyC" && term.hasSelection()) {
    setTimeout(() => term.clearSelection()); /* the next Ctrl+C interrupts */
    return false;
  }
  return true;
}

function createTerminal(tab) {
  /* links printed by a program (OSC 8) open nothing: the default asks and opens a window */
  const term = new Terminal({ ...terminalOptions(), cursorBlink: true, scrollback: 5000, linkHandler: { activate: () => {} } });
  const fit = new FitAddon.FitAddon();
  term.loadAddon(fit);
  term.attachCustomKeyEventHandler(event => clipboardKeys(term, event));
  term.onData(data => { if (tab.io.sid) api.terminal.write(tab.io.sid, data); });
  term.onResize(({ cols, rows }) => { if (tab.io.sid) api.terminal.resize(tab.io.sid, cols, rows); });
  return { term, fit, sid: null, used: false, started: false, refocused: -Infinity };
}
/* fit() needs a visible element: it is a no-op for tabs in the background */
function fitTerminal(tab) {
  const screen = tab.io.screen;
  if (tab.io.term.element && screen.offsetWidth && screen.offsetHeight) tab.io.fit.fit();
}

/* Scrolls what is on screen into the history. The pseudo console of the next run counts rows
   from the top of the screen, so its output has to start there. */
async function newScreen(term, heading) {
  const alternate = term.buffer.active.type === "alternate" ? "\x1b[?1049l" : "";
  await write(term, `${alternate}\x1b[0m\x1b[?25h`);
  if (term.buffer.active.cursorX) await write(term, "\r\n");
  await write(term, heading + "\r\n");
  const used = term.buffer.active.cursorY;
  await write(term, `\x1b[${term.rows};1H${"\n".repeat(used)}\x1b[H\x1b[2J`);
}
/* a line of the application, below whatever the process wrote, once it has ended */
function printNote(tab, text, color) {
  const term = tab.io.term;
  term.write("", () => {
    const leave = term.buffer.active.type === "alternate" ? "\x1b[?1049l" : "";
    term.write(leave, () => term.write(`${term.buffer.active.cursorX ? "\r\n" : ""}\x1b[${color}m${plain(text)}\x1b[0m\r\n\x1b[?25l`)); /* no cursor: nothing reads */
  });
}
const DIM = 90, RED = 31;

addText({
  portBusy: ["Port {n} is being used by {x}.", "La porta {n} è usata da {x}.", "A porta {n} está sendo usada por {x}."],
  freePort: ["End it and start", "Termina e avvia", "Encerrar e rodar"],
  runAnyway: ["Run anyway", "Esegui comunque", "Rodar mesmo assim"],
});

/* who holds the port, or null. A process that was just stopped may take a moment to let go. */
async function portHolder(port) {
  let holder = null;
  for (let attempt = 0; attempt < 5; attempt++) {
    holder = await api.terminal.portHolder(port);
    if (!holder) return null;
    await new Promise(done => setTimeout(done, 200));
  }
  return holder;
}
/* the name of what holds it: one of our tabs, or a program */
function holderName(holder) {
  const tab = holder.sid && tabOfRun(holder.sid);
  return tab ? tabName(tab) : `${holder.name || "?"} (PID ${holder.pid})`;
}
/* Only a command of this application is ever ended: other programs are not ours to close. */
const holderTab = conflict => {
  const tab = conflict.sid && tabOfRun(conflict.sid);
  return tab?.kind === "command" && tab.state === "run" ? tab : null;
};
async function freeAndStart(tab) {
  const other = holderTab(tab.conflict);
  if (other) await stopProcess(other);
  restartCommand(tab.id);
}
/* "Run anyway": the port check is skipped once */
function startAnyway(tab) {
  call(tab, "clear");
  startProcess(tab, findItem(tab.id).item.cmd, { anyway: true });
}
async function restartSession(tab) {
  if (tab.restarting || !tab.io.started) return;
  tab.restarting = true;
  try { await stopProcess(tab); } finally { delete tab.restarting; }
  if (tabOf(tab.id) !== tab) return;
  tab.state = "idle";
  render();
  tab.io.term.write("\x1bc");
  startProcess(tab, "");
  call(tab, "focus");
}

async function startProcess(tab, command, { anyway = false } = {}) {
  const { shell, cwd } = placeOf(tab);
  const io = tab.io;
  const sid = `${tab.id}.${++runNumber}`;
  io.sid = sid;
  delete tab.draft;
  if (tab.kind === "command") {
    const { item } = findItem(tab.id);
    const port = !anyway && command === item.cmd ? item.port : null;
    delete tab.conflict;
    delete tab.exitCode;
    tab.since = Date.now();
    tab.heading = `${promptOf(shell, cwd)} ${plain(command)}`;
    tab.state = "run";
    io.used = true;
    io.heading.firstChild.textContent = promptOf(shell, cwd);
    io.heading.lastChild.textContent = command;
    render();
    fitTerminal(tab);
    if (tab === currentTab()) io.term.focus();
    await newScreen(io.term, `\x1b[34m${plain(promptOf(shell, cwd))}\x1b[0m ${plain(command)}`);
    if (io.sid !== sid) return; /* stopped in the meantime */
    if (port) {
      const holder = await portHolder(port);
      if (io.sid !== sid) return;
      if (holder) {
        io.sid = null;
        tab.state = "fail";
        tab.conflict = { port, ...holder };
        printNote(tab, t("portBusy", { n: port, x: holderName(holder) }), RED);
        failed(tab);
        return render();
      }
    }
    countRun();
  }
  const error = await api.terminal.start(sid, shell, cwd, command, io.term.cols, io.term.rows);
  if (io.sid !== sid) return api.terminal.kill(sid); /* stopped while it was starting */
  if (!error) return api.terminal.resize(sid, io.term.cols, io.term.rows);
  io.sid = null;
  tab.state = "fail";
  printNote(tab, t(error), RED);
  if (tab.kind === "command") failed(tab);
  render();
}
async function stopProcess(tab) {
  const sid = tab.io.sid;
  if (!sid) return; /* ended by itself, or never started */
  tab.io.sid = null;
  const stopped = tab.state === "run";
  if (stopped) {
    tab.state = "done";
    printNote(tab, "^C", RED);
    printNote(tab, t("interrupted"), DIM);
  }
  await api.terminal.kill(sid);
  /* only after the await: closeTab() calls this while it is still removing the tab */
  if (stopped) render();
}
/* into the error notebook, once the terminal has taken in everything written before */
function failed(tab) {
  const term = tab.io.term, heading = tab.heading;
  term.write("", () => term.write("", () => {
    if (tabOf(tab.id) === tab && tab.heading === heading) recordFailure(tab);
  }));
}
function finished(tab, code) {
  tab.io.sid = null;
  tab.state = code ? "fail" : "done";
  tab.exitCode = code;
  if (code && tab.kind === "command") failed(tab);
  printNote(tab, t("exited", { n: code }), code ? RED : DIM);
  const typing = tab === currentTab() && tab.element.contains(document.activeElement);
  render();
  const input = typing && tab.element.querySelector(".prompt input");
  if (input) {
    tab.io.refocused = performance.now();
    input.focus();
  }
}

/* the whole content of the screen and its history */
function terminalText(tabId) {
  const buffer = tabOf(tabId).io.term.buffer.active;
  let text = "";
  for (let i = 0; i < buffer.length; i++) {
    const line = buffer.getLine(i);
    text += (i && !line.isWrapped ? "\n" : "") + line.translateToString(true);
  }
  return text.trimEnd();
}

function terminalElement(tab) {
  const screen = el("div", { className: "screen" });
  const element = el("div", { className: "console" }, el("div", { className: "screen-pad" }, screen));
  tab.io = createTerminal(tab);
  tab.io.screen = screen;
  let frame = 0;
  tab.io.observer = new ResizeObserver(() => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => fitTerminal(tab));
  });
  tab.io.observer.observe(screen);
  return element;
}
const terminalView = {
  show(tab) {
    const io = tab.io;
    if (!io.term.element) io.term.open(io.screen);
    fitTerminal(tab);
  },
  destroy(tab) {
    tab.io.observer.disconnect();
    tab.io.term.dispose();
    delete tab.io;
  },
};
/* what can be done about a command that failed; rebuilt only when it changes */
function showBar(tab, bar) {
  bar.hidden = tab.state !== "fail";
  if (bar.hidden) return void (bar.shown = "");
  const conflict = tab.conflict;
  const message = conflict ? t("portBusy", { n: conflict.port, x: holderName(conflict) })
    : tab.exitCode === undefined ? t("failedStart") : t("failedCode", { n: tab.exitCode });
  const key = [message, state.data.settings.lang, conflict && !!holderTab(conflict)].join("\n");
  if (bar.shown === key) return;
  bar.shown = key;
  bar.replaceChildren(el("span", { textContent: message }));
  if (conflict) {
    if (holderTab(conflict)) bar.append(button(t("freePort"), () => freeAndStart(tab), "solid"));
    bar.append(button(t("runAnyway"), () => startAnyway(tab), "quiet"));
  }
  bar.append(button(t("copyAi"), () => showReport(report(tab)), conflict ? "quiet" : "solid"));
  bar.append(button(t("agSendError"), () => newAgent(findItem(tab.id).project.id, t("agFix") + "\n\n" + report(tab).text), "quiet"));
}
registerView("command", {
  ...terminalView,
  create(tab) {
    const element = terminalElement(tab);
    const input = el("input", { spellcheck: false, oninput: e => tab.draft = e.target.value });
    input.onkeydown = e => {
      const text = input.value.trim();
      if (e.key !== "Enter" || e.ctrlKey || !text) return;
      e.preventDefault(); /* the terminal takes the focus and must not receive this Enter */
      if (e.repeat || performance.now() - tab.io.refocused < ENTER_GUARD_MS) return;
      startProcess(tab, text);
    };
    tab.io.heading = el("div", { className: "heading" }, el("span"), el("span"));
    element.prepend(tab.io.heading);
    element.append(el("div", { className: "bar", hidden: true }), el("div", { className: "prompt" }, el("span"), input));
    element.onclick = e => {
      if (!e.target.closest(".screen, input") && !String(getSelection())) terminalView.focus(tab, element);
    };
    return element;
  },
  update(tab, element) {
    const { shell, cwd, command } = placeOf(tab);
    const prompt = element.querySelector(".prompt"), input = prompt.querySelector("input");
    element.classList.toggle("fresh", !tab.io.used); /* nothing ran yet: only the prompt */
    prompt.hidden = tab.state === "run";
    prompt.querySelector("span").textContent = promptOf(shell, cwd);
    input.ariaLabel = t("typeCommand");
    const value = tab.draft ?? command;
    if (input.value !== value) input.value = value;
    showBar(tab, element.querySelector(".bar"));
  },
  focus(tab, element) {
    const prompt = element.querySelector(".prompt");
    if (prompt.hidden) tab.io.term.focus();
    else prompt.querySelector("input").focus();
  },
  /* restart: empty the screen and the history */
  clear(tab) {
    tab.io.used = false;
    tab.io.term.write("\x1bc");
  },
});
const shellView = {
  ...terminalView,
  create: terminalElement,
  show(tab) {
    terminalView.show(tab);
    if (tab.io.started) return;
    tab.io.started = true;
    startProcess(tab, ""); /* an interactive shell */
  },
  focus(tab) { tab.io.term.focus(); },
};
registerView("session", shellView);
registerView("terminal", shellView);

document.addEventListener("settingschange", () => {
  for (const tab of terminalTabs()) {
    Object.assign(tab.io.term.options, terminalOptions());
    fitTerminal(tab);
  }
});
apiReady.then(() => {
  api.terminal.output.connect((sid, data) => tabOfRun(sid)?.io.term.write(data));
  api.terminal.exited.connect((sid, code) => { const tab = tabOfRun(sid); if (tab) finished(tab, code); });
});
