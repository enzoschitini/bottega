/* PLACEHOLDER VIEW for command and session tabs, to be replaced by the terminal front (xterm.js).
   Keep the two globals used by tabs.js: startProcess(tab, command) and stopProcess(tab). */
const promptOf = (shell, cwd) => shell === "Git Bash" ? `${cwd} $` : shell === "CMD" ? `${cwd}>` : `PS ${cwd}>`;
function placeOf(tab) {
  if (tab.kind === "session") return { shell: tab.shell, cwd: tab.cwd, command: "" };
  const { item, project } = findItem(tab.id);
  return { shell: item.shell, cwd: cwdOf(project, item), command: item.cmd };
}
function printLine(tab, text, className = "") {
  tab.element.querySelector(".lines").append(el("div", { className, textContent: text }));
}
async function startProcess(tab, command) {
  const { shell, cwd } = placeOf(tab);
  delete tab.draft;
  tab.state = "run";
  printLine(tab, `${promptOf(shell, cwd)} ${command}`);
  render();
  const error = await api.terminal.start(tab.id, shell, cwd, command, 80, 24);
  if (!error) return;
  tab.state = "fail";
  printLine(tab, t(error), "err");
  render();
}
async function stopProcess(tab) {
  if (tab.state !== "run") return;
  tab.state = "done";
  printLine(tab, t("interrupted"), "dim");
  await api.terminal.kill(tab.id);
  render();
}
const terminalView = {
  create(tab) {
    const input = el("input", { spellcheck: false, oninput: e => tab.draft = e.target.value });
    input.onkeydown = e => {
      const text = input.value.trim();
      if (e.key === "Enter" && !e.ctrlKey && text) startProcess(tab, text);
    };
    return el("div", { className: "term" }, el("div", { className: "lines" }), el("div", { className: "prompt" }, el("span"), input));
  },
  update(tab, element) {
    const { shell, cwd, command } = placeOf(tab);
    const prompt = element.querySelector(".prompt"), input = prompt.querySelector("input");
    prompt.hidden = tab.state === "run";
    prompt.querySelector("span").textContent = promptOf(shell, cwd);
    input.ariaLabel = t("typeCommand");
    input.value = tab.draft ?? command;
  },
  focus(tab, element) { element.querySelector("input").focus(); },
  clear(tab, element) { element.querySelector(".lines").replaceChildren(); },
  destroy() {},
};
registerView("command", terminalView);
registerView("session", terminalView);
apiReady.then(() => {
  api.terminal.output.connect((sid, data) => { if (tabOf(sid)) printLine(tabOf(sid), data); });
  api.terminal.exited.connect((sid, code) => {
    const tab = tabOf(sid);
    if (!tab || tab.state !== "run") return;
    tab.state = code ? "fail" : "done";
    printLine(tab, t("exited", { n: code }), code ? "err" : "dim");
    render();
  });
});
