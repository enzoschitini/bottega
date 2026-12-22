/* Errors: hiding secrets, the report for an AI, the error notebook and the daily counts.

   Nothing is sent anywhere: a report is only shown and copied by the user. What is kept in
   data.json has been through redact() first, and is left out of exports. */
addText({
  copyAi: ["Copy error for AI", "Copia errore per l'IA", "Copiar erro para IA"],
  failedCode: ["The command failed with code {n}.", "Il comando è fallito con codice {n}.", "O comando falhou com código {n}."],
  failedStart: ["The command could not start.", "Impossibile avviare il comando.", "O comando não pôde ser iniciado."],
  reportTitle: ["Error report for AI", "Rapporto di errore per l'IA", "Relatório de erro para IA"],
  redacted: ["{n} sensitive value(s) hidden. Review before pasting anywhere.", "{n} valore/i sensibile/i nascosto/i. Controlla prima di incollare.", "{n} valor(es) sensível(is) ocultado(s). Revise antes de colar."],
  reviewIt: ["Review the text before pasting it anywhere. Nothing is sent by Bottega.", "Controlla il testo prima di incollarlo. Bottega non invia nulla.", "Revise o texto antes de colar. O Bottega não envia nada."],
  rIntro: ["I got this error. Explain the likely cause and how to fix it.", "Ho ottenuto questo errore. Spiega la causa probabile e come risolverlo.", "Tive este erro. Explique a causa provável e como resolver."],
  rProject: ["Project", "Progetto", "Projeto"], rFolder: ["Folder", "Cartella", "Pasta"], rCommand: ["Command", "Comando", "Comando"],
  rExit: ["Exit code", "Codice di uscita", "Código de saída"], rOutput: ["Last lines of output", "Ultime righe di output", "Últimas linhas da saída"],
  rRequest: ["Request", "Richiesta", "Requisição"], rResponse: ["Response", "Risposta", "Resposta"],
  rServer: ["Server output at that moment", "Output del server in quel momento", "Saída do servidor naquele momento"],
  notebook: ["Error notebook", "Quaderno degli errori", "Caderno de erros"],
  notebookEmpty: ["No errors recorded yet.", "Nessun errore registrato.", "Nenhum erro registrado ainda."],
  notebookText: ["Repeated errors are counted, not duplicated.", "Gli errori ripetuti vengono contati, non duplicati.", "Erros repetidos são contados, não duplicados."],
  clearAll: ["Clear notebook", "Svuota quaderno", "Limpar caderno"],
});

/* the same names as the headers kept in secrets.dat */
const SENSITIVE_NAME = /^(cookie|.*(auth|password|credential|session|token|secret|api-?key).*|.*[-_]key)$/i;
const MASK = "•••";
const SECRET_PATTERNS = [
  [/(authorization["']?\s*[:=]\s*["']?)(?:(?:bearer|basic|token)\s+)?[^\s'"•]+/gi, m => m[1] + MASK],
  [/((?:set-)?cookie["']?\s*:\s*["']?)[^\r\n'"•]+/gi, m => m[1] + MASK],
  [/\b(bearer\s+)[A-Za-z0-9._~+/=-]{8,}/gi, m => m[1] + MASK],
  [/([\w.-]*(?:api[_-]?key|token|secret|passw(?:or)?d|pwd|senha|credential|[_-]key)[\w.-]*["']?\s*[=:]\s*["']?)[^\s"',&;•]+/gi, m => m[1] + MASK],
  [/(--?(?:password|token|secret|api-?key|pwd)(?:\s+|=)["']?)[^\s"'•-][^\s"'•]*/gi, m => m[1] + MASK],
  [/(\w+:\/\/[^\s:/@]*:)[^\s@/•]+(@)/g, m => m[1] + MASK + m[2]],
  [/\b(sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|eyJ[\w-]+\.[\w-]+\.[\w-]+|xox[baprs]-[\w-]{10,})/g, () => MASK],
];
/* values the application already knows to be secret, hidden wherever they show up */
function knownSecrets() {
  const values = new Set();
  for (const { item } of allRequests()) {
    for (const line of item.headers.split("\n")) {
      const colon = line.indexOf(":");
      if (colon < 0 || !SENSITIVE_NAME.test(line.slice(0, colon).trim())) continue;
      const value = line.slice(colon + 1).trim();
      for (const part of [value, value.split(/\s+/).at(-1)]) if (part.length >= 6) values.add(part);
    }
  }
  return [...values].sort((a, b) => b.length - a.length);
}
function redact(text) {
  let n = 0;
  for (const value of knownSecrets()) {
    const pieces = text.split(value);
    n += pieces.length - 1;
    text = pieces.join(MASK);
  }
  for (const [pattern, replacement] of SECRET_PATTERNS) {
    text = text.replace(pattern, (...match) => { n++; return replacement(match); });
  }
  return { text, n };
}

const headerLines = request => request.headers.split("\n").map(line => line.trim()).filter(Boolean);
const lastLines = (text, count = 25) => text.split("\n").slice(-count).map(line => line.slice(0, 500)).join("\n");
const mainLine = text => {
  const lines = text.split("\n").filter(line => line.trim());
  return (lines.findLast(line => /error|erro|fail|exception|refused/i.test(line)) || lines.at(-1) || "").trim().slice(0, 200);
};
/* what the last run of a command wrote, from its prompt line on */
function lastRun(tab) {
  const text = terminalText(tab.id);
  const from = tab.heading ? text.lastIndexOf(tab.heading) : -1;
  return lastLines(from < 0 ? text : text.slice(from));
}

/* command, error and the request that caused it -> {text, n} */
function report(tab) {
  const block = (title, body) => `## ${title}\n\`\`\`\n${body}\n\`\`\``;
  const found = findItem(tab.id), { item, project } = found;
  const out = [t("rIntro")];
  if (found.kind === "request") {
    const answer = tab.response;
    const url = resolveUrl(item, project);
    out.push(`- ${t("rProject")}: ${project.name}\n- ${t("rFolder")}: ${project.path}`);
    out.push(block(t("rRequest"), [`${item.method} ${url}`, ...headerLines(item), item.body.slice(0, 2000)].filter(Boolean).join("\n")));
    out.push(block(t("rResponse"), answer.status === undefined
      ? (answer.port ? t("nothingOn", { n: answer.port }) : t("request_failed", { x: answer.error }))
      : `${answer.status} (${answer.ms} ms)\n${lastLines(String(answer.body).slice(0, 4000), 40)}`));
    const server = project.commands.find(command => command.port && url.includes(":" + command.port));
    const log = server && tabOf(server.id);
    if (log?.io.used) out.push(block(`${t("rServer")}: ${server.name}`, lastLines(terminalText(server.id), 12)));
  } else {
    out.push(`- ${t("rProject")}: ${project.name}\n- ${t("rFolder")}: ${cwdOf(project, item)}\n- ${t("rCommand")}: \`${item.cmd}\` (${item.shell})`
      + (tab.exitCode === undefined ? "" : `\n- ${t("rExit")}: ${tab.exitCode}`));
    out.push(block(t("rOutput"), lastRun(tab)));
  }
  return redact(out.join("\n\n"));
}

function showReport({ text, n }) {
  const area = el("textarea", { value: text, spellcheck: false, ariaLabel: t("reportTitle") });
  toolDialog(t("reportTitle"), n ? t("redacted", { n }) : t("reviewIt"), [area], [
    button(t("copy"), e => { area.select(); copyText(area.value); e.target.textContent = t("copied"); }, "primary"),
  ]);
}

/* --- daily counts, kept for a week ----------------------------------------------------------- */
const dayKey = (date = new Date()) => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
const weekDates = () => Array.from({ length: 7 }, (_, i) => { const date = new Date(); date.setDate(date.getDate() - (6 - i)); return date; });
function today() {
  const metrics = state.data.metrics ??= {};
  const keep = new Set(weekDates().map(date => dayKey(date)));
  for (const key in metrics) if (!keep.has(key)) delete metrics[key];
  return metrics[dayKey()] ??= { runs: 0, fails: {} };
}
function countRun() {
  today().runs++;
  save();
}

/* --- the notebook ---------------------------------------------------------------------------- */
function recordFailure(tab) {
  const found = findItem(tab.id);
  if (!found) return;
  const { item, project, kind } = found;
  const answer = tab.response;
  const line = kind === "request"
    ? (answer.status !== undefined ? "HTTP " + answer.status : answer.port ? t("nothingOn", { n: answer.port }) : redact(String(answer.error)).text)
    : redact(mainLine(lastRun(tab))).text;
  const result = report(tab);
  const errors = project.errors ??= [];
  const old = errors.find(entry => entry.name === item.name && entry.line === line);
  const entry = old || { name: item.name, line, count: 0 };
  Object.assign(entry, { report: result.text.slice(0, 8000), hidden: result.n, when: new Date().toTimeString().slice(0, 5) });
  entry.count++;
  if (!old) errors.unshift(entry);
  errors.length = Math.min(errors.length, 30);
  const day = today();
  day.fails[project.id] = (day.fails[project.id] || 0) + 1;
  save();
}
const errorTotal = () => state.data.projects.reduce((sum, project) => sum + (project.errors?.length || 0), 0);
function showNotebook() {
  const items = state.data.projects.flatMap(project => (project.errors || []).map(entry => el("button", {
    type: "button", className: "list-item", onclick: () => showReport({ text: entry.report, n: entry.hidden }) },
    el("div", {}, el("strong", { textContent: `${project.name} / ${entry.name}` }), el("code", { textContent: entry.line })),
    el("span", { textContent: entry.when }), el("span", { className: "pill", textContent: "×" + entry.count }))));
  toolDialog(t("notebook"), items.length ? t("notebookText") : t("notebookEmpty"), [el("div", { className: "list" }, ...items)],
    items.length ? [button(t("clearAll"), () => {
      state.data.projects.forEach(project => delete project.errors);
      save();
      showNotebook();
    }, "left")] : []);
}
function renderNotes() {
  const badge = $("notes");
  badge.title = badge.ariaLabel = t("notebook");
  badge.querySelector("b")?.remove();
  const total = errorTotal();
  if (total) badge.append(el("b", { textContent: total }));
}
actions.notebook = showNotebook;
