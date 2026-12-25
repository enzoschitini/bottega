/* Open tabs, one element per tab, and everything drawn around them.

   A tab is a saved item ("command", "request", "terminal") or a free terminal ("session"),
   which belongs to the project it was opened from (`tab.project`) or to none.

   A view is registered per tab kind:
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
/* a saved terminal is stored among the commands, but has a kind of its own on screen */
const tabKind = found => !found ? null : found.item.terminal ? "terminal" : found.kind;
const isFree = tab => tab?.kind === "session" || tab?.kind === "agent";
const isShell = tab => tab?.kind === "session" || tab?.kind === "terminal";
/* the project a tab belongs to, or null: a free terminal stays open when its project is removed */
function projectOf(tab) {
  if (!tab) return null;
  if (tab.kind === "agent") return projectOfAgent(agentOf(tab.id)) || null;
  if (tab.kind !== "session") return findItem(tab.id)?.project || null;
  return state.data.projects.find(project => project.id === tab.project) || null;
}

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
  if (!tabOf(id)) addTab({ id, kind: tabKind(found) });
  go(id);
  call(tabOf(id), "focus");
}
/* opens and runs */
function runCommand(id) {
  openItem(id);
  const tab = tabOf(id);
  if (tab?.kind === "command" && tab.state !== "run") startProcess(tab, findItem(id).item.cmd);
  else if (tab?.kind === "terminal" && (tab.state === "done" || tab.state === "fail")) restartSession(tab);
}
/* runs, or runs again, without leaving the screen the user is on */
async function runInBackground(id) {
  const found = findItem(id);
  if (tabKind(found) !== "command") return;
  if (!tabOf(id)) addTab({ id, kind: "command" });
  const tab = tabOf(id);
  if (tab.restarting) return;
  if (tab.state === "run") {
    tab.restarting = true;
    try { await stopProcess(tab); } finally { delete tab.restarting; }
    if (tabOf(id) !== tab || !findItem(id)) return;
  }
  call(tab, "clear");
  startProcess(tab, findItem(id).item.cmd);
}
/* Ctrl+R: the command runs again, the request is sent again, a terminal gets a new shell */
function refreshTab() {
  const tab = currentTab();
  if (!tab) return;
  if (isShell(tab)) return restartSession(tab);
  restartCommand(tab.id);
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
  if (tab.kind === "terminal") return restartSession(tab);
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
  if (tab?.kind === "agent") { if (tab.state === "run") stopAgent(agentOf(tab.id)); }
  else if (tab && tab.kind !== "request" && tab.state === "run") stopProcess(tab);
}
function removeTab(id) {
  const i = tabs.findIndex(tab => tab.id === id);
  if (i < 0) return;
  const tab = tabs[i];
  /* closing a tab ends its process */
  if (tab.kind !== "request" && tab.kind !== "agent") stopProcess(tab);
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
  /* in the folder of the project on screen; from anywhere else, at the root of the computer */
  const project = projectOf(currentTab());
  if (project && !project.open) {
    project.open = true;
    save();
  }
  const n = ++sessionCount;
  const id = "s" + n;
  addTab({ id, kind: "session", n, project: project?.id ?? null, shell: state.data.settings.shell, cwd: project?.path || "C:\\" });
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

addText({
  groupTabs: ["Group tabs by project", "Raggruppa le schede per progetto", "Agrupar abas por projeto"],
  closeAll: ["Close all", "Chiudi tutte", "Fechar todas"],
  askCloseAll: ["{n} command(s) are running and will be stopped. Close all tabs?", "{n} comando/i in esecuzione verranno fermati. Chiudere tutte le schede?", "{n} comando(s) em execução serão interrompidos. Fechar todas as abas?"],
});
const HUES = ["#3987e5", "#d95926", "#199e70", "#9085e9", "#c98500"];
const closedGroups = new Set();
let lastActive = null;

function tabName(tab) {
  if (tab.kind === "agent") return nameOf(agentOf(tab.id));
  if (tab.kind !== "session") return findItem(tab.id).item.name;
  /* grouped tabs already carry the name of the project */
  const project = !prefs().grouped && projectOf(tab);
  return t("session", { n: tab.n }) + (project ? " · " + project.name : "");
}
const runningCommands = () => tabs.filter(tab => tab.kind === "command" && tab.state === "run").length;

function tabNode(s) {
  const name = tabName(s);
  const node = el("div", { className: "tab" + (s.id === active ? " on" : ""), role: "tab", tabIndex: 0, onclick: () => { go(s.id); call(s, "focus"); } },
    el("button", { className: "x", textContent: "✕", title: t("close") + " (Ctrl+W)", ariaLabel: t("close") + ": " + name, onclick: e => { e.stopPropagation(); closeTab(s.id); } }),
    el("span", { className: "name", textContent: name }),
    dot(s.id));
  node.onkeydown = e => { if (e.key === "Enter" && e.target === node) { e.preventDefault(); go(s.id); } };
  return node;
}
function groupOf(tab) {
  const project = projectOf(tab);
  if (!project) return { key: "terminals", name: t("terminals"), hue: "#8e8e93" };
  return { key: project.id, name: project.name, hue: HUES[state.data.projects.indexOf(project) % HUES.length] };
}
/* like the tab groups of a browser; going to a tab of a closed group opens it */
function groupedTabs() {
  const groups = new Map();
  for (const tab of tabs) {
    const group = groupOf(tab);
    if (!groups.has(group.key)) groups.set(group.key, { ...group, items: [] });
    groups.get(group.key).items.push(tab);
  }
  if (active !== lastActive && currentTab()) closedGroups.delete(groupOf(currentTab()).key);
  lastActive = active;
  return [...groups.values()].map(group => {
    const closed = closedGroups.has(group.key), current = group.items.some(tab => tab.id === active);
    const chip = el("button", { className: "group-chip" + (current ? " has-active" : ""), ariaExpanded: String(!closed), title: group.name,
      onclick: () => { closed ? closedGroups.delete(group.key) : closedGroups.add(group.key); render(); } },
      group.name, el("small", { textContent: group.items.length }));
    const set = el("div", { className: "set" + (closed ? " closed" : "") }, chip, ...(closed ? [] : group.items.map(tabNode)));
    set.style.setProperty("--hue", group.hue);
    set.style.setProperty("--n", group.items.length);
    return set;
  });
}
function closeAllTabs() {
  const busy = runningCommands();
  if (busy && !confirm(t("askCloseAll", { n: busy }))) return;
  state.data.projects.forEach(cancelStart);
  [...tabs].forEach(tab => removeTab(tab.id));
  render();
}
/* Only this part of the tab bar scrolls: with the wheel or by dragging it, with no scrollbar.
   It is kept between renders, so that it stays where the user left it. */
const strip = el("div", { className: "strip" });
let grabbed = null, dragged = false, revealed = null;
strip.addEventListener("wheel", e => {
  strip.scrollLeft += e.deltaY || e.deltaX;
  e.preventDefault();
}, { passive: false });
strip.addEventListener("mousedown", e => {
  dragged = false;
  if (e.button !== 0 || strip.scrollWidth <= strip.clientWidth) return;
  e.stopPropagation(); /* here a drag scrolls the tabs; it does not move the window */
  grabbed = { x: e.clientX, left: strip.scrollLeft };
});
document.addEventListener("mousemove", e => {
  if (!grabbed || (!dragged && Math.abs(e.clientX - grabbed.x) < 4)) return;
  dragged = true;
  strip.scrollLeft = grabbed.left + grabbed.x - e.clientX;
});
document.addEventListener("mouseup", () => grabbed = null);
/* the click that ends a drag does not select or close anything */
strip.addEventListener("click", e => {
  if (!dragged) return;
  dragged = false;
  e.stopPropagation();
}, true);
/* a tab that has just become the active one is scrolled into the strip */
function reveal() {
  const tab = strip.querySelector(".tab.on");
  if (tab && active !== revealed) {
    const box = tab.getBoundingClientRect(), frame = strip.getBoundingClientRect();
    /* the first tab of a group brings the name of the group with it */
    const left = tab.previousElementSibling?.classList.contains("group-chip") ? tab.parentElement.getBoundingClientRect().left : box.left;
    if (left < frame.left) strip.scrollLeft -= frame.left - left + 4;
    else if (box.right > frame.right) strip.scrollLeft += box.right - frame.right + 4;
  }
  revealed = active;
}
function renderTabs() {
  const grouped = prefs().grouped;
  $("tabs").hidden = !tabs.length;
  if (!tabs.length) return $("tabs").replaceChildren();
  const at = strip.scrollLeft;
  strip.replaceChildren(...(grouped ? groupedTabs() : tabs.map(tabNode)));
  $("tabs").replaceChildren(
    el("button", { className: "group-toggle", title: t("groupTabs"), ariaLabel: t("groupTabs"), ariaPressed: String(grouped),
      innerHTML: '<svg viewBox="0 0 16 16"><path d="M2 2.500h5v5H2zM9 2.500h5v5H9zM2 9.500h12v4H2z"/></svg>', onclick: () => actions.groupTabs() }),
    strip,
    el("button", { className: "close-all", textContent: "✕ " + t("closeAll"), onclick: closeAllTabs }));
  strip.scrollLeft = at;
  reveal();
}
actions.groupTabs = () => { prefs().grouped = !prefs().grouped; closedGroups.clear(); save(); };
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
  const info = tab && !isFree(tab) ? findItem(tab.id) : null;
  const project = projectOf(tab);
  const muted = textContent => el("span", { className: "cwd", textContent });
  $("cmdline").replaceChildren(...(
    !tab ? [muted(t("searchHint"))]
    : tab.kind === "agent" ? [muted(project.name + " "), muted(project.path)]
    : tab.kind === "session" ? [...(project ? [muted(project.name + " ")] : []), muted(tab.cwd)]
    : tab.kind === "terminal" ? [muted(project.name + " "), muted(cwdOf(project, info.item))]
    : tab.kind === "request" ? [muted(info.item.method + " "), resolveUrl(info.item, info.project)]
    : [muted(info.project.name + " "), info.item.cmd]));
  $("address").classList.toggle("running", tab?.state === "run");
  $("stop").disabled = !tab || tab.kind === "request" || tab.state !== "run";
  $("restart").disabled = !tab;
  const label = { run: t("stRun"), done: t("stDone"), fail: t("stFail"), idle: t("stIdle") };
  let left = t("noSession");
  if (tab) {
    const shell = tab.kind === "session" ? tab.shell : info?.kind === "command" ? info.item.shell : null;
    left = views[tab.kind].status?.(tab) ?? [label[tab.state], shell, tab.kind === "command" && tab.state === "idle" ? t("enterRun") : null].filter(Boolean).join(", ");
  }
  $("statusL").textContent = left;
  $("statusR").textContent = t("running", { n: runningCommands() });
  $("back").disabled = !past.length;
  $("fwd").disabled = !future.length;
}
function render() {
  syncAgents();
  /* tabs of items that were deleted (or replaced by an import) */
  for (const tab of [...tabs]) if (!isFree(tab) && tabKind(findItem(tab.id)) !== tab.kind) removeTab(tab.id);
  renderSidebar();
  renderTabs();
  renderFavs();
  if (!currentTab()) renderHome();
  renderView();
  renderChrome();
  renderNotes();
  renderAgentButton();
}
