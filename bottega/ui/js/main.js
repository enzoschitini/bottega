/* Favorites, home, search, window controls, shortcuts and start-up. */
function renderFavs() {
  const favs = allCommands().filter(x => x.item.fav);
  $("favs").replaceChildren(...favs.map(({ item }) => el("div", { className: "fav" },
    el("button", { onclick: () => openItem(item.id), title: item.cmd }, dot(item.id), item.name),
    playButton("play", item))),
    ...agents.filter(a => a.fav).map(a => el("div", { className: "fav" },
      el("button", { onclick: () => openAgent(a.id), title: statusText(a) }, "✦ ", nameOf(a)))));
  if (!$("favs").children.length) $("favs").append(el("span", { className: "hint", textContent: t("pinHint") }));
}
function search() {
  $("q").value = "";
  results();
  $("searchDialog").showModal();
}
function results() {
  const q = $("q").value.toLowerCase();
  const matches = (item, project, text) => `${item.name} ${text} ${project.name}`.toLowerCase().includes(q);
  const pick = id => () => { $("searchDialog").close(); openItem(id); };
  $("results").replaceChildren(
    ...allCommands().filter(({ item, project }) => matches(item, project, `${item.cmd} ${item.desc || ""}`)).map(({ item, project }) => row("", pick(item.id),
      dot(item.id), el("span", { className: "label", textContent: item.name }), el("code", { textContent: project.name }))),
    ...allRequests().filter(({ item, project }) => matches(item, project, `${item.url} ${item.desc || ""}`)).map(({ item, project }) => row("", pick(item.id),
      el("span", { className: "method " + item.method, textContent: item.method }), el("span", { className: "label", textContent: item.name }), el("code", { textContent: project.name }))));
  if (!$("results").children.length) $("results").append(el("p", { textContent: t("noResults") }));
}
$("q").oninput = results;
$("q").onkeydown = e => {
  if (e.key !== "Enter") return;
  e.preventDefault(); /* the terminal that takes the focus must not receive this Enter */
  $("results").querySelector(".row")?.click();
};
$("searchDialog").onclick = e => { if (e.target === $("searchDialog")) $("searchDialog").close(); };

Object.assign(actions, {
  side: () => $("app").classList.toggle("closed"),
  back: () => step(past, future),
  fwd: () => step(future, past),
  stop: () => stopTab(),
  restart: () => refreshTab(),
  new: () => newSession(),
  home: () => go(null),
  search,
  cancel: button => button.closest("dialog").close(),
  theme: () => {
    state.data.settings.theme = state.data.settings.theme === "light" ? "dark" : "light";
    applySettings();
    save();
  },
  settings: () => openSettings(),
  close: async () => { await flushSave(); await saveAgents(); api.windowApi.close(); },
  hide: () => api.windowApi.minimize(),
  full: () => api.windowApi.toggleMaximize(),
});
document.addEventListener("click", e => {
  const button = e.target.closest("[data-do]");
  if (button) actions[button.dataset.do](button);
});

/* App shortcuts have priority over the terminal: they are taken in the capture phase. */
/* the keys of a browser, for the tabs */
const TAB_KEYS = {
  t: () => actions.new(),
  w: () => { if (active) closeTab(active); },
  r: () => refreshTab(),
};
window.addEventListener("keydown", e => {
  if (!e.ctrlKey || e.altKey || e.metaKey) return;
  const key = e.key.toLowerCase(), tab = currentTab(), dialog = document.querySelector("dialog[open]");
  const tabKey = TAB_KEYS[key];
  /* behind the settings screen, as behind a dialog, no tab is opened, closed or run */
  const run = tabKey ? () => { if (!e.repeat && !dialog && !settingsOpen()) tabKey(); }
    : dialog ? null
    : key === "k" ? actions.search
    : key === "b" ? actions.side
    : key === "," ? actions.settings
    : key === "enter" && tab?.kind === "request" && !settingsOpen() ? () => views.request.submit?.(tab, tab.element)
    : null;
  if (!run) return;
  e.preventDefault(); /* even with a dialog open, the page must never reload or close */
  e.stopPropagation();
  run();
}, true);
/* Ctrl+C outside the terminal and the text fields, with nothing selected, stops the command */
document.addEventListener("keydown", e => {
  if (!e.ctrlKey || e.altKey || e.key.toLowerCase() !== "c" || String(getSelection())) return;
  if (!settingsOpen() && !e.target.closest("input, textarea, dialog, .tab-view")) stopTab();
});

/* window without the Windows frame: drag by the top bar, resize by the edges */
const onTitleBar = target => !target.closest("button, input, .capsule, .address, .tab, .fav");
let pressed = null;
document.querySelector("header").addEventListener("mousedown", e => {
  pressed = e.button === 0 && onTitleBar(e.target) ? { x: e.screenX, y: e.screenY } : null;
});
document.addEventListener("mousemove", e => {
  if (!pressed || Math.abs(e.screenX - pressed.x) + Math.abs(e.screenY - pressed.y) < 4) return;
  pressed = null;
  api.windowApi.startDrag();
});
document.addEventListener("mouseup", () => pressed = null);
document.querySelector("header").addEventListener("dblclick", e => { if (onTitleBar(e.target)) api.windowApi.toggleMaximize(); });
for (const edge of ["top", "bottom", "left", "right", "top-left", "top-right", "bottom-left", "bottom-right"]) {
  document.body.append(el("div", { className: "resize " + edge, onmousedown: e => { if (e.button === 0) { e.preventDefault(); api.windowApi.startResize(edge); } } }));
}

apiReady.then(async () => {
  await loadState();
  await loadAgents();
  state.shells = await api.terminal.shells();
  applySettings();
  render();
  window.appReady = true;
});
