/* Side bar: projects, folders, commands, requests and their dialogs. */
const FOLDER_ICON = '<svg viewBox="0 0 16 16"><path d="M1.5 4.5a1.5 1.5 0 0 1 1.5-1.5h3l1.5 1.5H13A1.5 1.5 0 0 1 14.500 6v5.500A1.500 1.500 0 0 1 13 13H3a1.500 1.500 0 0 1-1.500-1.500z"/></svg>';
const NEW_FOLDER_ICON = '<svg viewBox="0 0 16 16"><path d="M1.5 4.5a1.5 1.5 0 0 1 1.5-1.5h3l1.5 1.5H13A1.5 1.5 0 0 1 14.500 6v5.500A1.500 1.500 0 0 1 13 13H3a1.500 1.500 0 0 1-1.500-1.500zM8 7v4M6 9h4"/></svg>';
addText({ importStops: ["Importing may stop the commands that are running.",
  "L'importazione può fermare i comandi in esecuzione.", "A importação pode encerrar os comandos que estão rodando."] });
let drag = null, renaming = null, editingCommand = null, editingProject = null;

function action(label, title, fn) {
  return el("button", { className: "act", title, ariaLabel: title, textContent: label, onclick: e => { e.stopPropagation(); fn(); } });
}
function newFolder(project, kind) {
  const folder = { id: uid(), kind, name: t("newFolder"), open: true };
  project.folders.push(folder);
  project.open = true;
  renaming = folder.id;
  return folder;
}
function newRequest(project) {
  const request = { id: uid(), name: t("newRequest"), method: "GET", url: "{{base}}/", headers: "", body: "", folder: null };
  project.requests.push(request);
  project.open = true;
  save();
  openItem(request.id);
}
/* only accepts items of the same project and section */
function droppable(node, project, kind, onDrop, self) {
  const accepts = () => drag && drag.project === project && drag.kind === kind && drag.item !== self;
  node.ondragover = e => { if (accepts()) { e.preventDefault(); node.classList.add("drop"); } };
  node.ondragleave = e => { if (!node.contains(e.relatedTarget)) node.classList.remove("drop"); };
  node.ondrop = e => {
    if (!accepts()) return;
    e.preventDefault();
    const { item } = drag;
    drag = null;
    onDrop(item);
    save();
  };
  return node;
}
function itemRow(project, kind, item) {
  const className = "cmd" + (item.folder ? " inside" : "") + (item.id === active ? " on" : "");
  const node = kind === "commands"
    ? row(className, () => openItem(item.id),
        dot(item.id),
        el("span", { className: "label", textContent: item.name, title: item.cmd }),
        tabOf(item.id)?.state === "run" ? action("↻", t("restart"), () => restartCommand(item.id)) : playButton("act play", item),
        action("✎", t("edit"), () => editCommand(item.id)))
    : row(className, () => openItem(item.id),
        el("span", { className: "method " + item.method, textContent: item.method === "DELETE" ? "DEL" : item.method }),
        el("span", { className: "label", textContent: item.name, title: item.url }));
  node.draggable = true;
  node.ondragstart = e => {
    drag = { project, kind, item };
    e.dataTransfer.setData("text/plain", item.name);
    e.dataTransfer.effectAllowed = "move";
    node.classList.add("dragging");
  };
  node.ondragend = () => { drag = null; render(); };
  return droppable(node, project, kind, dragged => {
    /* dropping an item on another one creates a folder with both */
    if (!item.folder) item.folder = newFolder(project, kind).id;
    dragged.folder = item.folder;
  }, item);
}
function folderRow(project, folder) {
  const commit = keep => {
    if (renaming !== folder.id) return;
    const name = $("tree").querySelector("input").value.trim();
    if (keep && name) folder.name = name;
    renaming = null;
    save();
  };
  let label = el("span", { className: "label", textContent: folder.name, title: folder.name });
  if (renaming === folder.id) {
    label = el("input", { value: folder.name, ariaLabel: t("folderName"), onclick: e => e.stopPropagation(), onblur: () => commit(true) });
    label.onkeydown = e => {
      if (e.key === "Enter") commit(true);
      if (e.key === "Escape") commit(false);
    };
  }
  const node = row("group" + (folder.open ? " open" : ""), () => { folder.open = !folder.open; save(); },
    el("span", { className: "chev", textContent: "▸" }),
    el("span", { className: "folder-icon", innerHTML: FOLDER_ICON }),
    label,
    action("✎", t("renameFolder"), () => { renaming = folder.id; render(); }),
    action("✕", t("deleteFolder"), () => {
      project[folder.kind].forEach(i => { if (i.folder === folder.id) i.folder = null; });
      project.folders.splice(project.folders.indexOf(folder), 1);
      save();
    }));
  return droppable(node, project, folder.kind, dragged => { dragged.folder = folder.id; folder.open = true; });
}
function sectionRows(project, kind, title, addLabel, add) {
  const folderButton = el("button", { className: "act", title: t("newFolder"), ariaLabel: t("newFolder") + ": " + title, innerHTML: NEW_FOLDER_ICON,
    onclick: e => { e.stopPropagation(); newFolder(project, kind); save(); } });
  folderButton.dataset.newFolder = kind;
  const head = row("sub", () => {}, el("span", { className: "label", textContent: title }), folderButton, action("+", addLabel, add));
  /* dropping on the section title takes the item out of its folder */
  droppable(head, project, kind, dragged => dragged.folder = null);
  return [head,
    ...project.folders.filter(f => f.kind === kind).flatMap(f => [folderRow(project, f),
      ...(f.open ? project[kind].filter(i => i.folder === f.id).map(i => itemRow(project, kind, i)) : [])]),
    ...project[kind].filter(i => !i.folder).map(i => itemRow(project, kind, i))];
}
function renderSidebar() {
  /* never redraw in the middle of a drag or while a name is being typed */
  const typing = renaming && document.activeElement?.closest("#tree") && document.activeElement.tagName === "INPUT";
  if (drag || typing) return;
  $("tree").replaceChildren(...state.data.projects.flatMap(project => [
    row("folder" + (project.open ? " open" : ""), () => { project.open = !project.open; save(); },
      el("span", { className: "chev", textContent: "▸" }),
      el("span", { className: "label", textContent: project.name, title: project.path }),
      action("✎", t("editProject"), () => editProject(project.id))),
    ...(project.open ? [
      ...sectionRows(project, "commands", t("commands"), t("newCommand") + ": " + project.name, () => editCommand(null, project.id)),
      ...sectionRows(project, "requests", t("requests"), t("newRequest") + ": " + project.name, () => newRequest(project)),
    ] : []),
  ]));
  const input = $("tree").querySelector("input");
  if (input) { input.focus(); input.select(); }
}

function editCommand(id, projectId) {
  if (!state.data.projects.length) return editProject();
  const form = $("cmdForm"), found = id ? findItem(id) : null;
  editingCommand = id;
  form.reset();
  form.elements.project.replaceChildren(...state.data.projects.map(p => el("option", { value: p.id, textContent: p.name })));
  fillShells(form.elements.shell, found?.item.shell);
  form.elements.shell.value = found?.item.shell || state.data.settings.shell;
  if (found) {
    form.elements.name.value = found.item.name;
    form.elements.cmd.value = found.item.cmd;
    form.elements.fav.checked = found.item.fav;
    form.elements.sub.value = found.item.sub || "";
    form.elements.port.value = found.item.port || "";
  }
  form.elements.project.value = found?.project.id || projectId || state.data.projects[0].id;
  $("cmdTitle").textContent = t(id ? "editCommand" : "newCommand");
  $("delBtn").hidden = !id;
  $("cmdDialog").showModal();
}
$("cmdForm").onsubmit = e => {
  const fields = e.target.elements;
  const data = {
    name: fields.name.value.trim(), cmd: fields.cmd.value.trim(), shell: fields.shell.value, fav: fields.fav.checked,
    sub: fields.sub.value.trim().replace(/^[\\/]+|[\\/]+$/g, "").replaceAll("/", "\\"), port: Number(fields.port.value) || null,
  };
  const target = state.data.projects.find(p => p.id === fields.project.value);
  if (editingCommand) {
    const { item, project } = findItem(editingCommand);
    Object.assign(item, data);
    delete tabOf(item.id)?.draft;
    if (project !== target) {
      item.folder = null;
      project.commands.splice(project.commands.indexOf(item), 1);
      target.commands.push(item);
    }
  } else {
    target.commands.push({ id: uid(), ...data, folder: null });
  }
  target.open = true;
  save();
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
    if (await flushSave()) return; /* the file would not have the latest changes */
    const result = await api.store.exportData();
    if (result !== "cancelled") notify(t(result || "exported"));
  },
  /* replaces everything; nothing is run */
  importData: async () => {
    const warning = runningCommands() ? " " + t("importStops") : "";
    if (!confirm(t("confirmImport") + warning)) return;
    if (await flushSave()) return; /* what could not be written would be lost */
    const error = await api.store.importData();
    if (error === "cancelled") return;
    if (error) return notify(t(error));
    forgetChanges(); /* a pending save would write the old data over the imported one */
    $("setDialog").close();
    for (const tab of tabs) {
      delete tab.draft;
      if (tab.kind === "request") cancelWait(tab); /* it must not send the imported request */
    }
    await loadState();
    applySettings();
    render();
    notify(t("imported"));
  },
  removeProject: () => {
    if (!confirm(t("confirmProject"))) return;
    state.data.projects.splice(state.data.projects.indexOf(editingProject), 1);
    $("projDialog").close();
    save(); /* render() closes the tabs of the removed items */
  },
  delete: () => {
    if (!confirm(t("confirmCommand"))) return;
    const { item, project } = findItem(editingCommand);
    project.commands.splice(project.commands.indexOf(item), 1);
    $("cmdDialog").close();
    save();
  },
});
