/* Home screen: the mascot, what is running in each project, and the metrics. */
addText({
  petSleep: ["All quiet. Nothing runs until you say so.", "Tutto fermo. Nulla parte finché non lo dici tu.", "Tudo parado. Nada roda sem você mandar."],
  petWork: ["Working for you.", "Sto lavorando per te.", "Trabalhando para você."],
  petWorry: ["Something failed in \"{x}\".", "Qualcosa è andato storto in \"{x}\".", "Algo falhou em \"{x}\"."],
  petSleepAlt: ["Mascot sleeping", "Mascotte che dorme", "Mascote dormindo"],
  petWorkAlt: ["Mascot working", "Mascotte al lavoro", "Mascote trabalhando"],
  petWorryAlt: ["Mascot worried", "Mascotte preoccupata", "Mascote preocupado"],
  dashTitle: ["{n} running", "{n} in esecuzione", "{n} em execução"],
  thProcess: ["Process", "Processo", "Processo"], thStatus: ["Status", "Stato", "Estado"], thPort: ["Port", "Porta", "Porta"],
  thUptime: ["Uptime", "Attivo da", "Tempo"], thMem: ["Memory", "Memoria", "Memória"], thActions: ["Actions", "Azioni", "Ações"],
  stStop: ["Stopped", "Fermo", "Parado"], halt: ["Stop", "Ferma", "Parar"],
  goTerminal: ["Open terminal", "Apri il terminale", "Abrir o terminal"],
  vProcesses: ["Processes", "Processi", "Processos"], vMetrics: ["Metrics", "Metriche", "Métricas"],
  mRunning: ["Running now", "In esecuzione", "Rodando agora"], mRuns: ["Runs today", "Esecuzioni oggi", "Execuções hoje"],
  mFails: ["Failures today", "Errori oggi", "Falhas hoje"], mAvg: ["Average response", "Risposta media", "Resposta média"],
  mPerDay: ["Runs in the last 7 days", "Esecuzioni negli ultimi 7 giorni", "Execuções nos últimos 7 dias"],
  mByProject: ["Failures by project, last 7 days", "Errori per progetto, ultimi 7 giorni", "Falhas por projeto, últimos 7 dias"],
  mByRequest: ["Response time by request", "Tempo di risposta per richiesta", "Tempo de resposta por requisição"],
  mNote: ["Response times come from the requests open now.", "I tempi di risposta vengono dalle richieste aperte ora.", "Os tempos de resposta vêm das requisições abertas agora."],
  resetMetrics: ["Reset metrics", "Azzera metriche", "Zerar métricas"],
  askReset: ["Reset all metrics? The error notebook is kept.", "Azzerare le metriche? Il quaderno degli errori resta.", "Zerar as métricas? O caderno de erros é mantido."],
});

/* display choices that are remembered */
const prefs = () => state.data.ui ??= { view: "processes", grouped: false };

/* --- the mascot: the ⌘ of the logo with a face ----------------------------------------------- */
const PET_FACE = {
  sleep: '<path class="line" d="M9.5 11.2q1 .9 2 0M12.5 11.2q1 .9 2 0M11.2 13.6h1.6"/>',
  work: '<g class="eyes"><circle class="ink" cx="10.4" cy="11" r=".95"/><circle class="ink" cx="13.6" cy="11" r=".95"/></g><path class="line" d="M10.6 13.3q1.4 1.3 2.8 0"/>',
  worry: '<path class="line" d="M9.4 10l1.8-.7M14.6 10l-1.8-.7M10.6 14q1.4-1.2 2.8 0"/><circle class="ink" cx="10.4" cy="11.4" r=".8"/><circle class="ink" cx="13.6" cy="11.4" r=".8"/>',
};
const PET_TIME = { sleep: 4000, work: 900, worry: 2400 };
function pet(mood) {
  const box = el("div", { className: "pet-box" });
  box.innerHTML = `<svg class="pet ${mood}" viewBox="0 0 24 24" role="img"><g class="body"><rect class="face" x="8" y="8" width="8" height="8"/>`
    + `<path class="knot" d="M16 5v14a3 3 0 1 0 3-3H5a3 3 0 1 0 3 3V5a3 3 0 1 0-3 3h14a3 3 0 1 0-3-3"/>${PET_FACE[mood]}</g>`
    + (mood === "sleep" ? '<text class="zz" x="22" y="3">z</text>' : "") + "</svg>";
  const drawing = box.firstChild;
  drawing.setAttribute("aria-label", t({ sleep: "petSleepAlt", work: "petWorkAlt", worry: "petWorryAlt" }[mood]));
  /* the screen is redrawn often: the phase comes from the clock so the animation does not restart */
  drawing.style.setProperty("--phase", `-${Date.now() % PET_TIME[mood]}ms`);
  return box;
}

/* --- processes ------------------------------------------------------------------------------- */
let usage = {}; /* run id -> {cpu, mem} */
const uptime = since => { const s = Math.floor((Date.now() - since) / 1000); return s < 60 ? s + "s" : `${Math.floor(s / 60)}m ${s % 60}s`; };
const usageText = (sid, key) => !usage[sid] ? "—" : key === "cpu" ? Math.round(usage[sid].cpu) + "%" : Math.round(usage[sid].mem / 1048576) + " MB";

function processRow(command) {
  const tab = tabOf(command.id), status = tab?.state, up = status === "run";
  const cell = (text, className = "") => el("td", { textContent: text, className });
  const time = cell(up ? uptime(tab.since) : "—", "n");
  if (up) time.dataset.since = tab.since;
  const measure = key => {
    const node = cell(up ? usageText(tab.io.sid, key) : "—", "n");
    if (up) Object.assign(node.dataset, { sid: tab.io.sid, key });
    return node;
  };
  const buttons = el("td", { className: "n" },
    iconButton("terminal", t("goTerminal") + ": " + command.name, () => openItem(command.id)),
    ...(up ? [iconButton("again", t("restart") + ": " + command.name, () => runInBackground(command.id)),
      iconButton("stop", t("halt") + ": " + command.name, () => stopTab(command.id))]
      : [iconButton("play", t("run") + ": " + command.name, () => runInBackground(command.id), "go run")]));
  const mood = up ? "run" : status === "fail" ? "fail" : "";
  return el("tr", { className: up || status === "fail" ? "" : "off", title: t("goTerminal"), onclick: e => { if (!e.target.closest("button")) openItem(command.id); } },
    el("td", {}, el("button", { className: "name", textContent: command.name, onclick: () => openItem(command.id) })),
    el("td", { title: command.cmd }, el("code", { textContent: command.cmd })),
    el("td", {}, el("span", { className: "pill " + mood, textContent: t(up ? "stRun" : mood ? "stFail" : "stStop") })),
    cell(command.port || "—", "n"), time, measure("cpu"), measure("mem"), buttons);
}
function processCard(project, index) {
  const commands = project.commands.filter(c => !c.terminal); /* terminals are not processes */
  const up = project.commands.filter(c => tabOf(c.id)?.state === "run").length;
  const failed = project.commands.filter(c => tabOf(c.id)?.state === "fail").length;
  const toggle = el("button", { className: "card-toggle", ariaExpanded: String(!!project.dash), onclick: () => {
    project.dash = !project.dash;
    save();
    $("home").querySelectorAll(".card-toggle")[index]?.focus();
  } },
    el("span", { className: "chev", textContent: "▸" }),
    el("h2", { textContent: project.name }),
    el("span", { className: "pill" + (up ? " run" : ""), textContent: `${up}/${commands.length}` }));
  if (failed) toggle.append(el("span", { className: "pill fail", textContent: `${t("stFail")}: ${failed}` }));
  const all = up ? iconButton("stop", t("stopAll") + ": " + project.name, () => stopProject(project))
    : iconButton("play", t("startAll") + ": " + project.name, () => startProject(project), "go");
  const columns = [["thProcess", 17], ["rCommand", 23], ["thStatus", 12], ["thPort", 7, "n"], ["thUptime", 9, "n"], ["CPU", 7, "n"], ["thMem", 10, "n"], ["thActions", 15, "n"]];
  return el("section", { className: "card" },
    el("header", {}, toggle, all),
    el("div", { className: "scroll", hidden: !project.dash }, el("table", {},
      el("thead", {}, el("tr", {}, ...columns.map(([key, width, className = ""]) =>
        el("th", { textContent: TEXT[key] ? t(key) : key, className, style: `width:${width}%` })))),
      el("tbody", {}, ...commands.map(processRow)))));
}

/* --- metrics --------------------------------------------------------------------------------- */
const chart = (title, className, ...children) => el("section", { className: "box " + className }, el("h2", { textContent: title }), ...children);
const tip = (node, text) => { node.classList.add("tip"); node.dataset.tip = text; node.tabIndex = 0; node.ariaLabel = text; return node; };
function bars(rows, unit) {
  const max = Math.max(1, ...rows.map(row => row[1]));
  return rows.map(([name, value]) => {
    const fill = el("i");
    fill.style.width = value / max * 100 + "%";
    return tip(el("div", { className: "bar-row" }, el("span", { textContent: name }), el("div", {}, fill), el("b", { textContent: value + unit })), `${name}: ${value}${unit}`);
  });
}
function metrics() {
  const days = weekDates(), stored = state.data.metrics || {};
  const runs = days.map(date => stored[dayKey(date)]?.runs || 0);
  const failures = state.data.projects.map(project => [project.name,
    days.reduce((sum, date) => sum + (stored[dayKey(date)]?.fails[project.id] || 0), 0)]);
  const failedToday = Object.values(stored[dayKey()]?.fails || {}).reduce((sum, n) => sum + n, 0);
  const times = tabs.filter(tab => tab.kind === "request" && tab.response?.status !== undefined && !tab.response.forgotten)
    .map(tab => [findItem(tab.id).item.name, tab.response.ms]);
  const locale = { en: "en-US", it: "it-IT", pt: "pt-BR" }[state.data.settings.lang];
  const names = days.map(date => date.toLocaleDateString(locale, { weekday: "short" }));
  const tile = (label, value) => el("div", { className: "box" }, el("span", { textContent: label }), el("strong", { textContent: value }));
  return el("div", { className: "metrics" },
    el("div", { className: "tiles" },
      tile(t("mRunning"), runningCommands()), tile(t("mRuns"), runs[6]), tile(t("mFails"), failedToday),
      tile(t("mAvg"), times.length ? Math.round(times.reduce((sum, row) => sum + row[1], 0) / times.length) + " ms" : "0 ms")),
    chart(t("mPerDay"), "wide",
      el("div", { className: "cols" }, ...runs.map((n, i) => {
        const fill = el("i");
        fill.style.height = n / Math.max(1, ...runs) * 100 + "%";
        return tip(el("div", { className: "col" }, fill), `${names[i]}: ${n}`);
      })),
      el("div", { className: "axis" }, ...names.map(name => el("span", { textContent: name })))),
    chart(t("mByProject"), "", ...bars(failures, "")),
    chart(t("mByRequest"), "", ...bars(times.slice(0, 6), " ms")),
    el("div", { className: "reset" }, el("p", { textContent: t("mNote") }), button(t("resetMetrics"), resetMetrics)));
}
function resetMetrics() {
  if (!confirm(t("askReset"))) return;
  state.data.metrics = {};
  tabs.forEach(tab => { if (tab.response) tab.response.forgotten = true; });
  save();
}

/* --- the screen ------------------------------------------------------------------------------ */
function renderHome() {
  const view = prefs().view;
  const failed = allCommands().find(x => !x.item.terminal && tabOf(x.item.id)?.state === "fail")?.item;
  const count = runningCommands();
  const mood = failed ? "worry" : count ? "work" : "sleep";
  const line = failed ? t("petWorry", { x: failed.name }) : t(count ? "petWork" : "petSleep");
  const option = (name, key) => el("button", { textContent: t(key), ariaPressed: String(view === name), onclick: () => { prefs().view = name; save(); } });
  const scroll = $("home").scrollTop;
  $("home").replaceChildren(el("div", { className: "dash" },
    el("div", { className: "hero" }, pet(mood), el("div", {}, el("h1", { textContent: "Bottega" }),
      el("p", { textContent: count ? `${t("dashTitle", { n: count })}. ${line}` : line }))),
    el("div", { className: "switch" }, option("processes", "vProcesses"), option("agents", "vAgents"), option("metrics", "vMetrics")),
    ...(view === "agents" ? [agentBoard()] : view === "metrics" ? [metrics()] : state.data.projects.map(processCard))));
  $("home").scrollTop = scroll;
}

/* time, processor and memory change without anything else being redrawn */
let ticks = 0;
setInterval(() => {
  if (!state.loaded || $("home").hidden || document.hidden) return;
  for (const node of $("home").querySelectorAll("[data-since]")) node.textContent = uptime(+node.dataset.since);
  if (++ticks % 2 || !runningCommands()) return;
  api.terminal.stats().then(found => {
    usage = found || {};
    for (const node of $("home").querySelectorAll("[data-sid]")) node.textContent = usageText(node.dataset.sid, node.dataset.key);
  });
}, 1000);
