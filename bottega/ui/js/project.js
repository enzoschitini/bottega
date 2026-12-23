/* Tools of a whole project: start and stop it, detect commands, the repository file. */
addText({
  startAll: ["Start project", "Avvia progetto", "Subir projeto"], stopAll: ["Stop project", "Ferma progetto", "Parar projeto"],
  startAllText: ["These commands will run, in this order:", "Verranno eseguiti questi comandi, in quest'ordine:", "Estes comandos vão rodar, nesta ordem:"],
  startAllNone: ["No command is marked to start with the project. Edit a command and mark it.", "Nessun comando è segnato per partire con il progetto. Modifica un comando e segnalo.", "Nenhum comando está marcado para subir com o projeto. Edite um comando e marque."],
  detect: ["Detect commands", "Rileva comandi", "Detectar comandos"],
  detectText: ["Found in the project files. Only what you tick is saved, and nothing runs.", "Trovati nei file del progetto. Si salva solo ciò che selezioni, e nulla viene eseguito.", "Encontrados nos arquivos do projeto. Só o que você marcar é salvo, e nada é executado."],
  detectNone: ["No new command found.", "Nessun nuovo comando trovato.", "Nenhum comando novo encontrado."],
  addSelected: ["Add selected", "Aggiungi selezionati", "Adicionar marcados"],
  addAll: ["Add all", "Aggiungi tutti", "Adicionar todos"],
  repoFile: ["Repository file", "File del repository", "Arquivo do repositório"],
  repoText: ["bottega.json goes in the project folder and travels with the code, so the team gets the same commands. Secrets are left out; review it anyway.", "bottega.json va nella cartella del progetto e viaggia con il codice, così il team ha gli stessi comandi. I segreti restano fuori; controlla comunque.", "O bottega.json vai na pasta do projeto e junto com o código, para o time ter os mesmos comandos. Segredos ficam de fora; revise mesmo assim."],
  repoSave: ["Save to repository", "Salva nel repository", "Salvar no repositório"],
  repoSaved: ["bottega.json saved", "bottega.json salvato", "bottega.json salvo"],
  repoReplace: ["Replace the bottega.json that is already in the project folder?", "Sostituire il bottega.json già presente nella cartella del progetto?", "Substituir o bottega.json que já está na pasta do projeto?"],
  repoImport: ["Read the team's file", "Leggi il file del team", "Ler o arquivo do time"],
  repoNew: ["New in the team's file. Read each command before adding it. Importing never runs anything.", "Novità nel file del team. Leggi ogni comando prima di aggiungerlo. L'importazione non esegue mai nulla.", "Novidades no arquivo do time. Leia cada comando antes de adicionar. Importar nunca executa nada."],
  repoNone: ["There is no valid bottega.json in the project folder.", "Nella cartella del progetto non c'è un bottega.json valido.", "Não há um bottega.json válido na pasta do projeto."],
});

const listItem = (title, detail, ...extra) => el("div", { className: "list-item" },
  el("div", {}, el("strong", { textContent: title }), el("code", { textContent: detail })), ...extra);
const newCommandItem = data => ({ id: uid(), shell: state.data.settings.shell, sub: "", port: null, fav: false, boot: false, folder: null, ...data });

/* start: always shows what will run first; the commands start one after the other */
const starting = new Map(); /* project id -> timers not yet fired */
function cancelStart(project) {
  (starting.get(project.id) || []).forEach(clearTimeout);
  starting.delete(project.id);
}
function startProject(project) {
  const list = project.commands.filter(command => command.boot && !command.terminal);
  const rows = list.map((command, i) => el("div", { className: "list-item" }, el("span", { className: "pill", textContent: i + 1 }),
    el("div", {}, el("strong", { textContent: command.name }), el("code", { textContent: command.cmd }))));
  toolDialog(`${t("startAll")}: ${project.name}`, list.length ? t("startAllText") : t("startAllNone"), [el("div", { className: "list" }, ...rows)],
    list.length ? [button(t("startAll"), () => {
      $("toolDialog").close();
      cancelStart(project);
      starting.set(project.id, list.map(({ id }, i) => setTimeout(() => {
        if (findItem(id) && tabOf(id)?.state !== "run") runCommand(id);
      }, i * 700)));
    }, "primary")] : []);
}
function stopProject(project) {
  cancelStart(project);
  project.commands.forEach(command => stopTab(command.id));
}

async function detectCommands(project) {
  const found = (await api.project.detect(project.path)).filter(({ cmd }) => !project.commands.some(c => c.cmd === cmd && !c.sub));
  const boxes = found.map(() => el("input", { type: "checkbox" }));
  const rows = found.map(({ name, cmd, file }, i) => el("label", { className: "list-item" }, boxes[i],
    el("div", {}, el("strong", { textContent: name }), el("code", { textContent: cmd })), el("span", { className: "pill", textContent: file })));
  toolDialog(`${t("detect")}: ${project.name}`, found.length ? t("detectText") : t("detectNone"), [el("div", { className: "list" }, ...rows)],
    found.length ? [button(t("addSelected"), () => {
      found.forEach(({ name, cmd }, i) => { if (boxes[i].checked) project.commands.push(newCommandItem({ name, cmd })); });
      project.open = true;
      $("toolDialog").close();
      save();
    }, "primary")] : []);
}

/* what goes into bottega.json: no sensitive header, no body, secrets masked */
function repoJson(project) {
  const clean = text => redact(text).text;
  const headers = request => headerLines(request).filter(line => !SENSITIVE_NAME.test(line.split(":")[0].trim())).map(clean);
  const description = entry => entry.desc ? clean(entry.desc) : undefined;
  return JSON.stringify({
    name: project.name,
    commands: project.commands.map(c => c.terminal
      ? { name: c.name, description: description(c), terminal: true, shell: c.shell, sub: c.sub || undefined }
      : { name: c.name, description: description(c), command: clean(c.cmd), shell: c.shell, sub: c.sub || undefined, port: c.port || undefined, startWithProject: c.boot || undefined }),
    requests: project.requests.map(r => ({ name: r.name, description: description(r), method: r.method, url: clean(r.url), headers: headers(r).length ? headers(r) : undefined })),
  }, null, 2);
}
function showRepo(project) {
  const area = el("textarea", { value: repoJson(project), readOnly: true, ariaLabel: "bottega.json" });
  toolDialog(`${t("repoFile")}: ${project.name}`, t("repoText"), [area], [
    button(t("repoImport"), () => showImport(project), "left"),
    button(t("repoSave"), async e => {
      const target = e.target;
      if (await api.project.readRepo(project.path) && !confirm(t("repoReplace"))) return;
      const error = await api.project.writeRepo(project.path, area.value);
      if (error) return notify(t(error));
      target.textContent = t("repoSaved");
    }, "primary"),
  ]);
}
async function showImport(project) {
  const file = await api.project.readRepo(project.path);
  /* terminals have no command to tell them apart: their name does */
  const same = (c, n) => (n.terminal ? c.terminal && c.name === n.name : c.cmd === n.cmd) && (c.sub || "") === n.sub;
  const commands = (file?.commands || []).filter(n => !project.commands.some(c => same(c, n)));
  const requests = (file?.requests || []).filter(n => !project.requests.some(r => r.method === n.method && r.url === n.url));
  const count = commands.length + requests.length;
  const rows = [
    ...commands.map(c => {
      const what = c.terminal ? t("kindTerminal") : c.cmd;
      return listItem(c.name, c.sub ? `${what}   (${c.shell}, ${c.sub})` : `${what}   (${c.shell})`);
    }),
    ...requests.map(r => listItem(r.name, `${r.method} ${r.url}`)),
  ];
  toolDialog(`${t("repoImport")}: ${project.name}`, !file ? t("repoNone") : count ? t("repoNew") : t("detectNone"),
    [el("div", { className: "list wrap" }, ...rows)],
    count ? [button(t("addAll"), () => {
      commands.forEach(c => project.commands.push(newCommandItem(c.terminal ? { ...c, cmd: "", port: null, boot: false } : c)));
      requests.forEach(r => project.requests.push({ id: uid(), folder: null, ...r }));
      project.open = true;
      $("toolDialog").close();
      save();
    }, "primary")] : []);
}
