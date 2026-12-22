/* The request tabs: editor, curl import and export, response, and "run the server and send again".

   A tab keeps: pane (headers | body | curl), view (body | headers), rid (the answer being waited
   for) and response ({status, …} or {error, port}). */
addText({
  binaryBody: ["binary, {n} bytes", "binario, {n} byte", "binário, {n} bytes"],
  previewCut: ["Showing the first {n} characters.", "Sono mostrati i primi {n} caratteri.", "Mostrando os primeiros {n} caracteres."],
  curlNotRead: ["Could not read this curl command.", "Impossibile leggere questo comando curl.", "Não foi possível ler este comando curl."],
});
const METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"];
const PREVIEW_CHARS = 100000; /* more than this makes the page slow to draw */
let PORT_TIMEOUT_MS = 30000;
let ridCount = 0;

/* a new id for each wait, so that a late answer to an older one is ignored */
const newRid = tab => tab.rid = `${tab.id}:${++ridCount}`;
const withBase = ({ item, project }) => ({ ...item, base: project.base });
/* writing only real changes keeps the caret where the user is typing */
const setValue = (field, value) => { if (field.value !== value) field.value = value; };
const part = (element, name) => element.querySelector(`[data-part="${name}"]`);

function segment(tab, key, items) {
  return items.map(([value, label]) => el("button", {
    textContent: label, className: tab[key] === value ? "on" : "", onclick: () => { tab[key] = value; render(); },
  }));
}


function startWaiting(tab) {
  newRid(tab);
  tab.state = "run";
  delete tab.waitingFor;
  delete tab.response;
  render();
}
function dispatch(tab) {
  const found = findItem(tab.id);
  if (!found) return;
  startWaiting(tab);
  api.http.send(tab.rid, withBase(found));
}
/* one request at a time: asking again while it runs does nothing */
function sendRequest(tab) {
  if (tab.state !== "run") dispatch(tab);
}
/* an edited request is no longer the one that was waiting for the server */
function cancelWait(tab) {
  tab.cancellations = (tab.cancellations || 0) + 1; /* also for a resend still starting the server */
  if (!tab.waitingFor) return;
  api.http.cancel(tab.rid);
  delete tab.waitingFor;
  tab.rid = null;
  tab.state = "idle";
}

/* runs the command that serves the port (if it is not running), then sends when the port answers */
async function runAndResend(tab, commandId, port) {
  const cancellations = tab.cancellations;
  if (tabOf(commandId)?.state === "run") runCommand(commandId);
  else await restartCommand(commandId);
  if (tabOf(tab.id) !== tab || tab.cancellations !== cancellations) return;
  go(tab.id);
  if (tab.state === "run") return;
  startWaiting(tab);
  tab.waitingFor = port;
  api.http.waitPort(tab.rid, port, PORT_TIMEOUT_MS);
}

function createRequestView(tab) {
  tab.pane = "headers";
  tab.view = "body";
  /* looked up on every use: an import replaces the data objects */
  const edit = (field, apply) => () => { const found = findItem(tab.id); apply(found, field.value); save(); };
  const bound = (tag, className, props, apply) => {
    const field = el(tag, { className, spellcheck: false, ...props });
    field.oninput = edit(field, apply);
    return field;
  };
  const setItem = key => ({ item }, value) => { cancelWait(tab); item[key] = value; };

  const name = bound("input", "grow title", {}, ({ item }, value) => item.name = value);
  const method = el("select", {}, ...METHODS.map(m => el("option", { textContent: m })));
  method.onchange = edit(method, setItem("method"));
  const url = bound("input", "grow url", {}, setItem("url"));
  url.onkeydown = e => { if (e.key === "Enter") sendRequest(tab); };
  url.onpaste = e => {
    const text = e.clipboardData.getData("text").trim();
    if (!/^curl(\.exe)?\s/i.test(text)) return;
    e.preventDefault();
    api.http.fromCurl(text).then(parsed => {
      const found = findItem(tab.id);
      if (!found) return;
      if (!parsed) return notify(t("curlNotRead"));
      cancelWait(tab);
      Object.assign(found.item, parsed);
      save();
    });
  };
  const base = bound("input", "grow base", {}, ({ project }, value) => {
    /* the base is shared by every request of the project */
    tabs.filter(other => other.kind === "request" && findItem(other.id)?.project === project).forEach(cancelWait);
    project.base = value;
  });
  const headers = bound("textarea", "headers", { placeholder: "Authorization: Bearer my-token" }, setItem("headers"));
  const body = bound("textarea", "body", { placeholder: '{ "key": "value" }' }, setItem("body"));
  const curl = el("textarea", { className: "curl", readOnly: true, spellcheck: false });

  const remove = el("button", { className: "quiet delete", onclick: () => {
    if (!confirm(t("confirmRequest"))) return;
    const { item, project } = findItem(tab.id);
    closeTab(tab.id);
    project.requests.splice(project.requests.indexOf(item), 1);
    save();
  } });
  const send = el("button", { className: "send", title: "Ctrl+Enter", onclick: () => sendRequest(tab) });
  const panes = el("div", { className: "seg" });
  panes.dataset.part = "panes";
  const response = el("div", { className: "res" });
  response.dataset.part = "response";

  return el("div", { className: "api" },
    el("div", { className: "req" },
      el("div", { className: "line" }, name, remove),
      el("div", { className: "line" }, method, url, send),
      el("div", { className: "line" }, el("span", { className: "quiet", textContent: "{{base}} =" }), base),
      panes, headers, body, curl),
    response);
}

function updateRequestView(tab, element) {
  const found = findItem(tab.id);
  if (!found) return;
  const { item, project } = found;
  const field = selector => element.querySelector(selector);
  for (const [selector, value, label] of [
    ["input.title", item.name, "requestName"], ["select", item.method, "method"], ["input.url", item.url, "urlLabel"],
    ["input.base", project.base, "baseValue"], ["textarea.headers", item.headers, "headers"],
    ["textarea.body", item.body, "body"],
  ]) {
    setValue(field(selector), value);
    field(selector).ariaLabel = t(label);
  }
  field("input.url").placeholder = t("urlPh");
  field(".delete").textContent = t("delete");
  field(".send").textContent = t("send");
  field(".send").disabled = tab.state === "run";

  const panes = part(element, "panes");
  panes.replaceChildren(...segment(tab, "pane", [["headers", t("headers")], ["body", t("body")], ["curl", "cURL"]]));
  for (const pane of ["headers", "body", "curl"]) field("textarea." + pane).hidden = tab.pane !== pane;
  const curl = field("textarea.curl");
  curl.ariaLabel = t("curlLabel");
  if (tab.pane === "curl") {
    panes.append(el("button", { textContent: t("copy"), onclick: e => {
      navigator.clipboard?.writeText(curl.value);
      e.target.textContent = t("copied");
    } }));
    api.http.toCurl(withBase(found)).then(text => setValue(curl, text));
  }
  showResponse(tab, part(element, "response"), project);
}

/* rebuilt only when what it shows changes, so scrolling and selection survive other redraws */
function showResponse(tab, box, project) {
  const answer = tab.response;
  const server = answer?.port ? project.commands.find(command => command.port === answer.port) : null;
  const key = [tab.state, tab.view, state.data.settings.lang, server?.id, server?.name].join("\n");
  if (box.shownAnswer === answer && box.shownKey === key) return;
  box.shownAnswer = answer;
  box.shownKey = key;

  if (!answer) {
    return box.replaceChildren(el("p", { className: "empty res-head", textContent: t(tab.state === "run" ? "sending" : "sendHint") }));
  }
  if (answer.status === undefined) {
    const message = answer.port ? t("nothingOn", { n: answer.port }) : t("request_failed", { x: answer.error });
    const failure = el("div", { className: "empty res-head" }, el("span", { className: "err-text", textContent: message }));
    if (server) failure.append(el("button", { className: "solid", textContent: t("runResend", { x: server.name }),
      onclick: () => runAndResend(tab, server.id, answer.port) }));
    failure.append(button(t("copyAi"), () => showReport(report(tab)), server ? "quiet" : "solid"));
    return box.replaceChildren(failure);
  }
  const reason = { 201: t("created"), 401: t("unauthorized") }[answer.status] ?? answer.reason ?? "";
  const head = el("div", { className: "res-head" },
    el("span", { className: answer.status < 400 ? "ok-text" : "err-text", textContent: `${answer.status} ${reason}` }),
    el("span", { textContent: answer.ms + " ms" }),
    el("span", { textContent: answer.size + " bytes" }));
  if (answer.truncated) head.append(el("span", { className: "cut", textContent: t("truncated") }));
  let shown = answer.headers;
  if (tab.view === "body") {
    shown = answer.binary ? t("binaryBody", { n: answer.size }) : answer.body;
    if (shown.length > PREVIEW_CHARS) {
      shown = shown.slice(0, PREVIEW_CHARS);
      head.append(el("span", { className: "cut", textContent: t("previewCut", { n: PREVIEW_CHARS }) }));
    }
  }
  head.append(el("div", { className: "seg" }, ...segment(tab, "view", [["body", t("response")], ["headers", t("headers")]])));
  if (tab.state === "fail") head.append(button(t("copyAi"), () => showReport(report(tab)), "solid"));
  box.replaceChildren(head, el("pre", { textContent: shown }));
}

registerView("request", {
  create: createRequestView,
  update: updateRequestView,
  submit: sendRequest,
  status(tab) {
    return tab.state === "run" ? t("sending") : tab.response?.status ? `${t("response")} ${tab.response.status}` : t(tab.response ? "noAnswer" : "notSent");
  },
  destroy(tab) { if (tab.state === "run") api.http.cancel(tab.rid); },
});

function answered(tab, response) {
  delete tab.waitingFor;
  tab.response = response;
  tab.state = response.status < 400 ? "done" : "fail";
  if (tab.state === "fail") recordFailure(tab);
  render();
}
const waitingTab = rid => tabs.find(tab => tab.kind === "request" && tab.rid === rid);
apiReady.then(() => {
  api.http.response.connect((rid, response) => {
    const tab = waitingTab(rid);
    if (tab) answered(tab, response);
  });
  api.http.portReady.connect((rid, ok) => {
    const tab = waitingTab(rid);
    if (!tab) return;
    if (ok) dispatch(tab);
    else answered(tab, { error: "", port: tab.waitingFor });
  });
});
