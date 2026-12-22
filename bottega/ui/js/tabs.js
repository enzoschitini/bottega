/* Open tabs, one element per tab, and everything drawn around them.

   A view is registered per tab kind ("command", "session", "request"):
     create(tab) -> element        called once, when the tab opens
     update(tab, element)          on every render while the tab is the visible one
     destroy(tab, element)         when the tab closes
   Optional:
     show(tab, element)            the element has just become visible
     focus(tab, element)           the user asked for this tab
     submit(tab, element)          Ctrl+Enter, restart button (requests)
     clear(tab, element)           empty the output before a restart (terminals)
     status(tab) -> string         left side of the status bar
   tab.element is the element of the tab. render() never creates it again. */
const tabs = [];
const views = {};
let active = null, past = [], future = [], shown = null, sessionCount = 0;

const registerView = (kind, view) => views[kind] = view;
const tabOf = id => tabs.find(tab => tab.id === id);
const currentTab = () => tabOf(active);
const call = (tab, method) => tab && views[tab.kind][method]?.(tab, tab.element);

function addTab(tab) {
  tab.state = "idle";
  tabs.push(tab);
  tab.element = views[tab.kind].create(tab);
  tab.element.classList.add("tab-view");
  tab.element.hidden = true;
  $("views").append(tab.element);
}
function go(id, remember = true) {
  if (id !== active) {
    if (remember) { past.push(active); future = []; }
    active = id;
  }
  render();
}
function step(from, to) {
  while (from.length) {
    const id = from.pop();
    if (id === null || tabOf(id)) { to.push(active); return go(id, false); }
  }
}

/* opens the tab without running anything */
function openItem(id) {
  const found = findItem(id);
  if (!found) return;
  if (!tabOf(id)) addTab({ id, kind: found.kind });
  go(id);
  call(tabOf(id), "focus");
}
/* opens and runs */
function runCommand(id) {
  openItem(id);
  const tab = tabOf(id);
  if (tab?.kind === "command" && tab.state !== "run") startProcess(tab, findItem(id).item.cmd);
}
/* stops, empties the output and runs the saved command; for a request, sends it again */
async function restartCommand(id) {
  const tab = tabOf(id);
  if (!tab) {
    if (findItem(id)?.kind === "command") return runCommand(id);
    openItem(id);
    return call(tabOf(id), "submit");
  }
  if (tab.kind === "request") return call(tab, "submit");
  if (tab.kind !== "command" || tab.restarting) return;
  tab.restarting = true;
  try { await stopProcess(tab); } finally { delete tab.restarting; }
  /* the tab may have been closed, or the command deleted, while the process was ending */
  const found = findItem(id);
  if (tabOf(id) !== tab || !found) return;
  call(tab, "clear");
  go(id);
  startProcess(tab, found.item.cmd);
}
function stopTab(id = active) {
  const tab = tabOf(id);
  if (tab && tab.kind !== "request" && tab.state === "run") stopProcess(tab);
}
function removeTab(id) {
  const i = tabs.findIndex(tab => tab.id === id);
  if (i < 0) return;
  const tab = tabs[i];
  /* closing a tab ends its process */
  if (tab.kind !== "request") stopProcess(tab);
  call(tab, "destroy");
  tab.element.remove();
  tabs.splice(i, 1);
  if (active === id) active = (tabs[i] || tabs[i - 1])?.id ?? null;
  if (shown === id) shown = null;
}
function closeTab(id) {
  removeTab(id);
  render();
}
function newSession() {
  const project = findItem(active)?.project || state.data.projects[0];
  const n = ++sessionCount;
  const id = "s" + n;
  addTab({ id, kind: "session", n, shell: state.data.settings.shell, cwd: project?.path || "C:\\" });
  go(id);
  call(tabOf(id), "focus");
}

/* pieces shared by the sidebar, the favorites and the search */
function dot(id) {
  const value = tabOf(id)?.state;
  return el("span", { className: "dot" + (value === "run" ? " run" : value === "fail" ? " fail" : ""), title: t(value === "run" ? "loading" : value === "fail" ? "failed" : "stopped") });
}
function row(className, onclick, ...children) {
  const node = el("div", { className: "row " + className, tabIndex: 0, onclick }, ...children);
  node.onkeydown = e => {
    if (e.key !== "Enter" || e.target !== node) return;
    e.preventDefault(); /* the terminal that takes the focus must not receive this Enter */
    onclick();
  };
  return node;
}
function playButton(className, command) {
  return el("button", { className, textContent: "▶", title: t("run"), ariaLabel: t("run") + ": " + command.name, onclick: e => { e.stopPropagation(); runCommand(command.id); } });
}

const tabName = tab => tab.kind === "session" ? t("session", { n: tab.n }) : findItem(tab.id).item.name;
const runningCommands = () => tabs.filter(tab => tab.kind === "command" && tab.state === "run").length;

function renderTabs() {
  $("tabs").replaceChildren(...tabs.map(s => {
    const name = tabName(s);
    const node = el("div", { className: "tab" + (s.id === active ? " on" : ""), role: "tab", tabIndex: 0, onclick: () => { go(s.id); call(s, "focus"); } },
      el("button", { className: "x", textContent: "✕", ariaLabel: t("close") + ": " + name, onclick: e => { e.stopPropagation(); closeTab(s.id); } }),
      el("span", { className: "name", textContent: name }),
      dot(s.id));
    node.onkeydown = e => { if (e.key === "Enter" && e.target === node) { e.preventDefault(); go(s.id); } };
    return node;
  }));
  $("tabs").hidden = !tabs.length;
}
function renderView() {
  const tab = currentTab();
  $("home").hidden = !!tab;
  $("views").hidden = !tab;
  for (const other of tabs) other.element.hidden = other !== tab;
  if (!tab) { shown = null; return; }
  call(tab, "update");
  if (shown !== tab.id) {
    shown = tab.id;
    call(tab, "show");
  }
}
function renderChrome() {
  const tab = currentTab();
  const info = tab && tab.kind !== "session" ? findItem(tab.id) : null;
  const muted = textContent => el("span", { className: "cwd", textContent });
  $("cmdline").replaceChildren(...(
    !tab ? [muted(t("searchHint"))]
    : tab.kind === "session" ? [muted(tab.cwd)]
    : tab.kind === "request" ? [muted(info.item.method + " "), resolveUrl(info.item, info.project)]
    : [muted(info.project.name + " "), info.item.cmd]));
  $("address").classList.toggle("running", tab?.state === "run");
  $("stop").disabled = !tab || tab.kind === "request" || tab.state !== "run";
  $("restart").disabled = !info;
  const label = { run: t("stRun"), done: t("stDone"), fail: t("stFail"), idle: t("stIdle") };
  let left = t("noSession");
  if (tab) {
    const shell = tab.kind === "session" ? tab.shell : info.kind === "command" ? info.item.shell : null;
    left = views[tab.kind].status?.(tab) ?? [label[tab.state], shell, info?.kind === "command" && tab.state === "idle" ? t("enterRun") : null].filter(Boolean).join(", ");
  }
  $("statusL").textContent = left;
  $("statusR").textContent = t("running", { n: runningCommands() });
  $("back").disabled = !past.length;
  $("fwd").disabled = !future.length;
}
function render() {
  /* tabs of items that were deleted (or replaced by an import) */
  for (const tab of [...tabs]) if (tab.kind !== "session" && !findItem(tab.id)) removeTab(tab.id);
  renderSidebar();
  renderTabs();
  renderFavs();
  renderHome();
  renderView();
  renderChrome();
}
