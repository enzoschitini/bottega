/* Side bar: the totals, one list per project (folders, commands, requests and saved terminals in
   the order the user wants, then its open terminals), the generic terminals, and the dialogs of
   items and projects. */
addText({
  importStops: ["Importing may stop the commands that are running.",
    "L'importazione può fermare i comandi in esecuzione.", "A importação pode encerrar os comandos que estão rodando."],
  menuEdit: ["Edit", "Modifica", "Editar"], menuCopy: ["Duplicate", "Duplica", "Duplicar"], menuDelete: ["Delete", "Elimina", "Excluir"],
  menuFav: ["Add to favorites", "Aggiungi ai preferiti", "Favoritar"], menuUnfav: ["Remove from favorites", "Togli dai preferiti", "Tirar dos favoritos"],
  menuRename: ["Rename", "Rinomina", "Renomear"], menuDeleteFolder: ["Delete folder and contents", "Elimina cartella e contenuto", "Excluir pasta e o que há nela"],
  askFolder: ["Delete the folder \"{x}\" and the {n} item(s) inside it?", "Eliminare la cartella \"{x}\" e i suoi {n} elementi?", "Excluir a pasta \"{x}\" e os {n} item(ns) dentro dela?"],
  askItem: ["Delete \"{x}\"?", "Eliminare \"{x}\"?", "Excluir \"{x}\"?"],
  newItem: ["New item", "Nuovo elemento", "Novo item"], editRequest: ["Edit request", "Modifica richiesta", "Editar requisição"],
  kindCommand: ["Command", "Comando", "Comando"], kindRequest: ["Request", "Richiesta", "Requisição"],
  terminals: ["Terminals", "Terminali", "Terminais"],
  boot: ["Starts with the project", "Parte con il progetto", "Sobe junto com o projeto"],
  subPort: ["Port {n}", "Porta {n}", "Porta {n}"],
  saveItem: ["Save", "Salva", "Salvar"],
  editTerminal: ["Edit terminal", "Modifica terminale", "Editar terminal"],
  askTerminal: ["Delete this terminal? This cannot be undone.", "Eliminare questo terminale? Non si può annullare.", "Excluir este terminal? Não dá para desfazer."],
  oneProject: ["1 project", "1 progetto", "1 projeto"], manyProjects: ["{n} projects", "{n} progetti", "{n} projetos"],
  oneItem: ["1 item", "1 elemento", "1 item"], manyItems: ["{n} items", "{n} elementi", "{n} itens"],
  collapseAll: ["Collapse all", "Comprimi tutto", "Recolher tudo"],
  expandAll: ["Expand all", "Espandi tutto", "Expandir tudo"],
  openFolder: ["Open folder", "Apri la cartella", "Abrir a pasta"],
});
let drag = null, renaming = null, editingCommand = null, editingProject = null, terminalsOpen = true;

/* --- order: every folder and item has a position among its siblings -------------------------- */
const everything = project => [...project.folders, ...project.commands, ...project.requests];
function ensurePos(project) {
  const missing = entry => typeof entry.pos !== "number";
  if (!everything(project).some(missing)) return;
  let max = Math.max(0, ...everything(project).map(entry => entry.pos || 0));
  /* data from before the single list keeps the order it had on screen */
  const old = [...project.folders.filter(f => f.kind !== "requests"), ...project.commands,
    ...project.folders.filter(f => f.kind === "requests"), ...project.requests];
  for (const entry of old) if (missing(entry)) entry.pos = ++max;
}
const isFolder = (project, entry) => project.folders.includes(entry);
const folderOf = (project, item) => project.folders.some(folder => folder.id === item.folder) ? item.folder : null;
const siblings = (project, folderId) => everything(project)
  .filter(entry => isFolder(project, entry) ? !folderId : folderOf(project, entry) === folderId)
  .sort((a, b) => a.pos - b.pos);
function place(project, entry, folderId, target, after) {
  if (!isFolder(project, entry)) entry.folder = folderId;
  const list = siblings(project, folderId).filter(other => other !== entry);
  const at = target ? list.indexOf(target) + (after ? 1 : 0) : list.length;
  list.splice(at, 0, entry);
  list.forEach((other, i) => other.pos = i + 1);
}
function newFolder(project) {
  ensurePos(project);
  const folder = { id: uid(), name: t("newFolder"), open: true };
  project.folders.push(folder);
  ensurePos(project);
  project.open = true;
  renaming = folder.id;
  return folder;
}

/* --- drag and drop ---------------------------------------------------------------------------- */
function dragSource(node, project, entry) {
  node.draggable = true;
  node.ondragstart = e => {
    drag = { project, entry };
    e.dataTransfer.setData("text/plain", entry.name);
    e.dataTransfer.effectAllowed = "move";
    node.classList.add("dragging");
  };
  node.ondragend = () => { drag = null; render(); };
}
/* zone(height of the pointer, 0 to 1) -> "before" | "after" | "into" */
function dropTarget(node, accepts, zone, onDrop) {
  const clear = () => node.classList.remove("drop-before", "drop-after", "drop-into");
  const where = e => { const box = node.getBoundingClientRect(); return zone((e.clientY - box.top) / box.height); };
  node.ondragover = e => { if (!drag || !accepts()) return; e.preventDefault(); clear(); node.classList.add("drop-" + where(e)); };
  node.ondragleave = e => { if (!node.contains(e.relatedTarget)) clear(); };
  node.ondrop = e => {
    if (!drag || !accepts()) return;
    e.preventDefault();
    const { entry } = drag, at = where(e);
    drag = null;
    onDrop(entry, at);
    save();
  };
}

/* --- rows ------------------------------------------------------------------------------------ */
function removeItem(project, item) {
  for (const list of [project.commands, project.requests]) if (list.includes(item)) list.splice(list.indexOf(item), 1);
}
function duplicate(project, item) {
  const list = project.commands.includes(item) ? project.commands : project.requests;
  list.push({ ...item, id: uid(), name: item.name + " (2)", pos: item.pos + 0.5, ...("fav" in item ? { fav: false } : {}) });
  save();
}
function itemRow(project, item) {
  const isTerminal = !!item.terminal, isCommand = project.commands.includes(item) && !isTerminal;
  const tab = tabOf(item.id), status = tab?.state;
  const state = status === "fail" ? t("stFail") : !isCommand || status !== "run" ? "" : item.port ? t("subPort", { n: item.port }) : t("stRun");
  const sub = state ? el("small", { textContent: state }) : item.desc ? el("small", { className: "desc", textContent: item.desc }) : null;
  const lead = isCommand ? dot(item.id)
    : isTerminal ? el("span", { className: "terminal-icon", innerHTML: icon("terminal") })
    : el("span", { className: "method " + item.method, textContent: item.method === "DELETE" ? "DEL" : item.method });
  const hint = [item.desc, isCommand ? item.cmd : item.url].filter(Boolean).join("\n") || item.name;
  const node = row(["item", isCommand ? "cmd" : isTerminal ? "terminal" : "request", folderOf(project, item) ? "inside" : "", item.id === active ? "on" : "", (isCommand || isTerminal) && status ? status : ""].filter(Boolean).join(" "),
    () => openItem(item.id),
    el("span", { className: "lead" }, lead),
    el("span", { className: "label", title: hint }, el("span", { textContent: item.name }), ...(sub ? [sub] : [])));
  const up = isCommand && status === "run";
  if (isTerminal) node.append(iconButton("terminal", t("goTerminal") + ": " + item.name, () => runCommand(item.id), "go"));
  else {
    const stopButton = iconButton("stop", t("halt") + ": " + item.name, () => stopTab(item.id));
    stopButton.disabled = !up;
    node.append(up ? iconButton("again", t("restart") + ": " + item.name, () => restartCommand(item.id), "go")
      : iconButton("play", t("run") + ": " + item.name, () => {
        if (isCommand) return runCommand(item.id);
        openItem(item.id);
        restartCommand(item.id);
      }, "go"), stopButton);
  }
  withMenu(node, () => [
    [t("menuEdit"), () => editCommand(item.id)],
    (isCommand || isTerminal) && [t(item.fav ? "menuUnfav" : "menuFav"), () => { item.fav = !item.fav; save(); }],
    [t("menuCopy"), () => duplicate(project, item)],
    [t("menuDelete"), () => { if (confirm(t("askItem", { x: item.name }))) { removeItem(project, item); save(); } }, true],
  ]);
  dragSource(node, project, item);
  const grouping = () => !folderOf(project, item) && !isFolder(project, drag.entry);
  dropTarget(node, () => drag.project === project && drag.entry !== item && !(folderOf(project, item) && isFolder(project, drag.entry)),
    y => grouping() && y > .3 && y < .7 ? "into" : y < .5 ? "before" : "after",
    (dragged, at) => {
      if (at !== "into") return place(project, dragged, folderOf(project, item), item, at === "after");
      /* dropping in the middle of another item creates a folder with both */
      const folder = newFolder(project);
      folder.pos = item.pos;
      place(project, item, folder.id);
      place(project, dragged, folder.id);
    });
  return node;
}
function folderRow(project, folder) {
  const commit = keep => {
    if (renaming !== folder.id) return;
    const name = $("tree").querySelector("input").value.trim();
    if (keep && name) folder.name = name;
    renaming = null;
    save();
  };
  let label = el("span", { className: "label", title: folder.name }, el("span", { textContent: folder.name }));
  if (renaming === folder.id) {
    label = el("input", { value: folder.name, ariaLabel: t("folderName"), onclick: e => e.stopPropagation(), onblur: () => commit(true) });
    label.onkeydown = e => {
      if (e.key === "Enter") commit(true);
      if (e.key === "Escape") commit(false);
    };
  }
  const inside = () => [...project.commands, ...project.requests].filter(item => item.folder === folder.id);
  const node = row("group" + (folder.open ? " open" : ""), () => { folder.open = !folder.open; save(); },
    el("span", { className: "lead" }, el("span", { className: "folder-icon", innerHTML: icon("folder") })),
    label,
    el("span", { className: "count", textContent: inside().length }),
    el("span", { className: "chev", textContent: "▸" }));
  withMenu(node, () => [
    [t("menuRename"), () => { renaming = folder.id; render(); }],
    [t("menuDeleteFolder"), () => {
      const items = inside();
      if (items.length && !confirm(t("askFolder", { x: folder.name, n: items.length }))) return;
      items.forEach(item => removeItem(project, item));
      project.folders.splice(project.folders.indexOf(folder), 1);
      save();
    }, true],
  ]);
  dragSource(node, project, folder);
  dropTarget(node, () => drag.project === project && drag.entry !== folder,
    y => isFolder(project, drag.entry) ? (y < .5 ? "before" : "after") : y < .25 ? "before" : y > .75 ? "after" : "into",
    (dragged, at) => {
      if (at === "into") { place(project, dragged, folder.id); folder.open = true; }
      else place(project, dragged, null, folder, at === "after");
    });
  return node;
}
function groupHead(className, name, count, onclick, open) {
  return row("project " + className + (open ? " open" : ""), onclick,
    el("span", { className: "chev", textContent: "▸" }),
    el("span", { className: "label", textContent: name, title: name }),
    el("span", { className: "count", textContent: count }));
}
function projectBlock(project) {
  ensurePos(project);
  const projects = state.data.projects;
  const commands = project.commands.filter(c => !c.terminal);
  const up = commands.filter(c => tabOf(c.id)?.state === "run").length;
  const head = groupHead("", project.name, `${up}/${commands.length}`, () => { project.open = !project.open; save(); }, project.open);
  head.append(
    iconButton("plus", t("newItem") + ": " + project.name, () => editCommand(null, project.id)),
    iconButton("folder", t("openFolder") + ": " + project.name, () => openProjectFolder(project)),
    up ? iconButton("stop", t("stopAll") + ": " + project.name, () => stopProject(project))
      : iconButton("play", t("startAll") + ": " + project.name, () => startProject(project), project.commands.some(c => c.boot) ? "go" : ""));
  withMenu(head, () => [
    [t("newItem"), () => editCommand(null, project.id)],
    [t("newAgent"), () => newAgent(project.id)],
    [t("newFolder"), () => { newFolder(project); save(); }],
    [t("detect"), () => detectCommands(project)],
    [t("repoFile"), () => showRepo(project)],
    [t("editProject"), () => editProject(project.id)],
  ]);
  /* a drag without a project is a project being moved among projects */
  if (projects.length > 1) dragSource(head, null, project);
  dropTarget(head, () => drag.project === project || (drag.project === null && drag.entry !== project),
    y => drag.project === null ? (y < .5 ? "before" : "after") : "into",
    (dragged, at) => {
      if (at === "into") return place(project, dragged, null);
      projects.splice(projects.indexOf(dragged), 1);
      projects.splice(projects.indexOf(project) + (at === "after" ? 1 : 0), 0, dragged);
    });
  const items = [...project.commands, ...project.requests];
  const body = !project.open ? [] : siblings(project, null).flatMap(entry => !isFolder(project, entry) ? [itemRow(project, entry)]
    : [folderRow(project, entry), ...(entry.open ? items.filter(i => i.folder === entry.id).sort((a, b) => a.pos - b.pos).map(i => itemRow(project, i)) : [])]);
  const sessions = project.open ? tabs.filter(tab => tab.kind === "session" && tab.project === project.id) : [];
  return el("div", { className: "block" }, head, ...body, ...sessions.map(sessionRow), ...(project.open ? agentRows(project) : []));
}
function sessionRow(tab) {
  return row("item session" + (tab.id === active ? " on" : ""), () => { go(tab.id); call(tab, "focus"); },
    el("span", { className: "lead" }, el("span", { className: "dot" })),
    el("span", { className: "label" }, el("span", { textContent: t("session", { n: tab.n }) }), el("small", { textContent: tab.shell })));
}
function terminalBlock() {
  const sessions = tabs.filter(tab => tab.kind === "session" && !projectOf(tab));
  if (!sessions.length) return [];
  return [el("div", { className: "block" },
    groupHead("plain", t("terminals"), sessions.length, () => { terminalsOpen = !terminalsOpen; render(); }, terminalsOpen),
    ...(terminalsOpen ? sessions.map(sessionRow) : []))];
}
/* totals of the projects, and a way to tidy up when much is open */
function renderSideHead() {
  const projects = state.data.projects;
  const items = projects.reduce((sum, project) => sum + project.commands.length + project.requests.length, 0);
  const count = (n, one, many) => n === 1 ? t(one) : t(many, { n });
  $("sideHead").hidden = !projects.length;
  /* one button: closes what is open, or opens everything when all is closed */
  const open = projects.some(project => project.open) || (terminalsOpen && tabs.some(tab => tab.kind === "session" && !projectOf(tab)));
  $("sideHead").replaceChildren(
    el("span", { textContent: `${count(projects.length, "oneProject", "manyProjects")} · ${count(items, "oneItem", "manyItems")}` }),
    iconButton(open ? "collapse" : "expand", t(open ? "collapseAll" : "expandAll"), () => setAllOpen(!open)));
}
function setAllOpen(open) {
  for (const project of state.data.projects) {
    project.open = open;
    project.folders.forEach(folder => folder.open = open);
  }
  terminalsOpen = open;
  save();
}
async function openProjectFolder(project) {
  const error = await api.project.openFolder(project.path);
  if (error) notify(t(error));
}
function renderSidebar() {
  /* never redraw in the middle of a drag or while a name is being typed */
  const typing = renaming && document.activeElement?.closest("#tree") && document.activeElement.tagName === "INPUT";
  if (drag || typing) return;
  renderSideHead();
  const top = $("tree").scrollTop;
  $("tree").replaceChildren(...state.data.projects.map(projectBlock), ...terminalBlock());
  $("tree").scrollTop = top;
  const input = $("tree").querySelector("input");
  if (input) { input.focus(); input.select(); }
}

/* --- dialogs --------------------------------------------------------------------------------- */
/* the fields that only some kinds have; a disabled one is not required either */
const KIND_FIELDS = {
  command: ["cmd", "sub", "port", "shell", "fav", "boot"],
  request: ["method", "url"],
  terminal: ["sub", "shell", "fav"],
};
function showKind(kind) {
  for (const name of new Set(Object.values(KIND_FIELDS).flat())) {
    const field = $("cmdForm").elements[name], hidden = !KIND_FIELDS[kind].includes(name);
    field.disabled = hidden;
    field.closest("label").hidden = hidden;
  }
}
/* opens the form of a new item, or of the item with this id */
function editCommand(id, projectId) {
  if (!state.data.projects.length) return editProject();
  const form = $("cmdForm"), found = id ? findItem(id) : null;
  const kind = tabKind(found) || "command", item = found?.item;
  editingCommand = id;
  form.reset();
  form.elements.project.replaceChildren(...state.data.projects.map(p => el("option", { value: p.id, textContent: p.name })));
  fillShells(form.elements.shell, item?.shell);
  form.elements.kind.value = kind;
  for (const radio of form.elements.kind) radio.disabled = !!id;
  form.elements.shell.value = item?.shell || state.data.settings.shell;
  form.elements.method.value = item?.method || "GET";
  form.elements.url.value = item?.url ?? "{{base}}/";
  if (item) {
    form.elements.name.value = item.name;
    form.elements.desc.value = item.desc || "";
  }
  if (kind !== "request" && item) {
    form.elements.cmd.value = item.cmd;
    form.elements.fav.checked = item.fav;
    form.elements.boot.checked = !!item.boot;
    form.elements.sub.value = item.sub || "";
    form.elements.port.value = item.port || "";
  }
  form.elements.project.value = found?.project.id || projectId || state.data.projects[0].id;
  $("cmdTitle").textContent = t(!id ? "newItem" : { command: "editCommand", request: "editRequest", terminal: "editTerminal" }[kind]);
  $("delBtn").hidden = !id || kind === "request"; /* a request is deleted from its own tab */
  showKind(kind);
  $("cmdDialog").showModal();
}
$("cmdForm").onchange = e => {
  if (e.target.name !== "kind") return;
  showKind(e.target.value);
};
$("cmdForm").onsubmit = e => {
  const fields = e.target.elements;
  const kind = fields.kind.value || "command";
  const list = kind === "request" ? "requests" : "commands";
  const name = fields.name.value.trim(), desc = fields.desc.value.trim();
  const folderText = () => fields.sub.value.trim().replace(/^[\\/]+|[\\/]+$/g, "").replaceAll("/", "\\");
  const data = kind === "request"
    ? { name, method: fields.method.value, url: fields.url.value.trim() }
    : {
      name, shell: fields.shell.value, fav: fields.fav.checked, sub: folderText(),
      ...(kind === "terminal" ? { cmd: "", boot: false, port: null, terminal: true }
        : { cmd: fields.cmd.value.trim(), boot: fields.boot.checked, port: Number(fields.port.value) || null }),
    };
  if (desc) data.desc = desc;
  const target = state.data.projects.find(p => p.id === fields.project.value);
  target.open = true;
  if (editingCommand) {
    const { item, project } = findItem(editingCommand);
    const tab = tabOf(item.id);
    if (kind === "request" && tab && (item.method !== data.method || item.url !== data.url)) cancelWait(tab);
    Object.assign(item, data);
    if (!desc) delete item.desc;
    delete tab?.draft;
    if (project !== target) {
      item.folder = null;
      delete item.pos;
      project[list].splice(project[list].indexOf(item), 1);
      target[list].push(item);
    }
    return save();
  }
  const item = { id: uid(), ...data, ...(kind === "request" ? { headers: "", body: "" } : {}), folder: null };
  target[list].push(item);
  save();
  if (kind === "request") openItem(item.id);
};
function editProject(id) {
  const form = $("projForm");
  const project = state.data.projects.find(p => p.id === id);
  editingProject = project || null;
  form.reset();
  if (project) {
    form.elements.name.value = project.name;
    form.elements.path.value = project.path;
  }
  $("projTitle").textContent = t(project ? "editProject" : "newProject");
  $("projSave").textContent = t(project ? "saveChanges" : "createProject");
  $("delProject").hidden = !project;
  $("projDialog").showModal();
}
$("projForm").onsubmit = e => {
  const fields = e.target.elements;
  const data = { name: fields.name.value.trim(), path: fields.path.value.trim() };
  if (editingProject) Object.assign(editingProject, data);
  else state.data.projects.push({ id: uid(), ...data, base: "http://127.0.0.1:8000", open: true, folders: [], commands: [], requests: [] });
  save();
};
Object.assign(actions, {
  project: () => editProject(),
  command: () => editCommand(null),
  pickFolder: async () => {
    const field = $("projForm").elements.path;
    const chosen = await api.store.pickFolder(field.value);
    if (chosen) field.value = chosen;
  },
  exportData: async () => {
    await saveAgents();
    if (await flushSave()) return; /* the file would not have the latest changes */
    const result = await api.store.exportData();
    if (result !== "cancelled") notify(t(result || "exported"));
  },
  /* replaces everything; nothing is run */
  importData: async () => {
    const warning = runningCommands() ? " " + t("importStops") : "";
    if (!confirm(t("confirmImport") + warning)) return;
    if (await flushSave()) return; /* what could not be written would be lost */
    importing = true;
    const error = await api.store.importData();
    if (error) importing = false;
    if (error === "cancelled") return;
    if (error) return notify(t(error));
    forgetChanges(); /* a pending save would write the old data over the imported one */
    $("setDialog").close();
    state.data.projects.forEach(cancelStart);
    for (const tab of tabs) {
      delete tab.draft;
      if (tab.kind === "request") cancelWait(tab); /* it must not send the imported request */
    }
    await loadState();
    restoreAgents();
    importing = false;
    applySettings();
    render();
    notify(t("imported"));
  },
  removeProject: () => {
    if (!confirm(t("confirmProject"))) return;
    cancelStart(editingProject);
    state.data.projects.splice(state.data.projects.indexOf(editingProject), 1);
    $("projDialog").close();
    save(); /* render() closes the tabs of the removed items */
  },
  delete: () => {
    const { item, project } = findItem(editingCommand);
    if (!confirm(t(item.terminal ? "askTerminal" : "confirmCommand"))) return;
    removeItem(project, item);
    $("cmdDialog").close();
    save();
  },
});
