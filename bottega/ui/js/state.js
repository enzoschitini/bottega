/* The application data (the content of data.json) and small helpers used everywhere. */
const state = {
  data: { version: 1, settings: { lang: "en", theme: "dark", shell: "PowerShell", size: "13", onClose: "quit", controls: "mac", radius: "12", cpu: "on", mem: "on", gpu: "on", awake: "on", agentMode: "manual", agentModel: "default", agentEffort: "default", agentSound: "chime", agentVolume: "60", agentNotify: "on", agentMarkdown: "off" }, projects: [] },
  shells: ["PowerShell", "CMD", "Git Bash"], /* replaced by the installed ones at start */
  loaded: false, /* nothing is saved before the file has been read */
};
const $ = id => document.getElementById(id);
function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}
const uid = () => crypto.randomUUID().replaceAll("-", "");

const allCommands = () => state.data.projects.flatMap(project => project.commands.map(item => ({ item, project, kind: "command" })));
const allRequests = () => state.data.projects.flatMap(project => project.requests.map(item => ({ item, project, kind: "request" })));
const findItem = id => allCommands().find(x => x.item.id === id) || allRequests().find(x => x.item.id === id) || null;
const cwdOf = (project, command) => command.sub ? `${project.path.replace(/\\+$/, "")}\\${command.sub}` : project.path;
const resolveUrl = (request, project) => request.url.replaceAll("{{base}}", project.base);

/* handlers of the [data-do] buttons; each file adds its own */
const actions = {};

let noticeTimer = null;
function notify(message, ms = 6000) {
  $("notice").textContent = message;
  $("notice").hidden = false;
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => $("notice").hidden = true, ms);
}

/* save() redraws at once and writes 300 ms after the last change. What could not be written is
   tried again until it is. */
let saveTimer = null, changes = 0, written = 0;
let SAVE_RETRY_MS = 5000;
function save() {
  render();
  if (!state.loaded) return;
  changes++;
  saveLater(300);
}
function saveLater(ms) {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(flushSave, ms);
}
/* writes what is not on disk yet; -> "" or the error code */
async function flushSave() {
  clearTimeout(saveTimer);
  if (written === changes) return "";
  const version = changes;
  const error = await api.store.save(state.data);
  if (!error) written = Math.max(written, version);
  else {
    notify(t(error));
    saveLater(SAVE_RETRY_MS);
  }
  return error;
}
/* the data on disk has just replaced the one on screen: nothing of the latter is written */
function forgetChanges() {
  clearTimeout(saveTimer);
  written = changes;
}

/* asked by the application when it is quitting from outside the page (Alt+F4, tray) */
async function flushBeforeQuit() {
  try { await flushSave(); await saveAgents(); } finally { api.windowApi.flushed(); }
}

/* reads data.json; also used after an import (then call applySettings() and render()) */
async function loadState() {
  const { data, recovered, lost } = await api.store.load();
  data.settings = { ...state.data.settings, ...data.settings };
  state.data = data;
  state.loaded = true;
  if (recovered) notify(t("dataRecovered"));
  if (lost) notify(t("dataLost"), 30000);
}
