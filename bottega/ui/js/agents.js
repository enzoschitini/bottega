/* Claude Code agents: the board of the home screen, the tab of each agent and the attached images.
   Agents are kept in data/agents.json; closing a tab does not end one. After the app is reopened,
   an agent has no process until a message is sent to it, which resumes its conversation. `bottega/core/agent.py` describes
   the events handled by `agentEvent`. */
addText({
  vAgents: ["Agents", "Agenti", "Agentes"], agents: ["Agents", "Agenti", "Agentes"], newAgent: ["New agent", "Nuovo agente", "Novo agente"],
  agTask: ["First message (optional)", "Primo messaggio (facoltativo)", "Primeira mensagem (opcional)"],
  s_idle: ["Waiting for your message", "Aspetta un messaggio", "Aguardando sua mensagem"],
  agModeHint: ["Mode of new agents. It can be changed for each one.", "Modalità dei nuovi agenti. Si può cambiare per ciascuno.", "Modo dos agentes novos. Dá para mudar em cada um."],
  agModelHint: ["Model of new agents.", "Modello dei nuovi agenti.", "Modelo dos agentes novos."],
  agEffortHint: ["How much new agents think before answering.", "Quanto i nuovi agenti ragionano prima di rispondere.", "Quanto os agentes novos pensam antes de responder."],
  agStart: ["Start", "Avvia", "Começar"],
  agHint: ["Claude Code works directly in the project folder and uses your Claude plan. It asks before doing what you have not allowed.",
    "Claude Code lavora direttamente nella cartella del progetto e usa il tuo piano Claude. Chiede prima di fare ciò che non hai permesso.",
    "O Claude Code trabalha direto na pasta do projeto e usa o seu plano do Claude. Ele pergunta antes de fazer o que você não liberou."],
  s_working: ["Working", "Al lavoro", "Trabalhando"], s_waiting: ["Waiting for you", "Aspetta te", "Esperando você"],
  s_review: ["Ready to review", "Da rivedere", "Pronto para revisar"], s_stopped: ["Stopped", "Fermato", "Parado"],
  agEmpty: ["Nothing here.", "Niente qui.", "Nada aqui."],
  agTalk: ["Conversation", "Conversazione", "Conversa"], agChanges: ["Changes ({n})", "Modifiche ({n})", "Mudanças ({n})"],
  agRemove: ["Remove agent", "Rimuovi agente", "Remover agente"],
  agAskRemove: ["Remove \"{x}\"? The conversation is lost. Changes already made to files stay.",
    "Rimuovere \"{x}\"? La conversazione va persa. Le modifiche ai file restano.",
    "Remover \"{x}\"? A conversa se perde. As mudanças já feitas nos arquivos continuam."],
  agAllow: ["Allow", "Consenti", "Permitir"], agDeny: ["Deny", "Nega", "Negar"],
  agWants: ["Wants to use {x}:", "Vuole usare {x}:", "Quer usar {x}:"],
  agAllowed: ["Allowed", "Consentito", "Permitido"], agDenied: ["Denied", "Negato", "Negado"],
  agSay: ["Tell the agent something… (@ for files)", "Scrivi qualcosa all'agente… (@ per i file)", "Diga algo ao agente… (@ para arquivos)"],
  agComment: ["Comment on this line", "Commenta questa riga", "Comentar esta linha"],
  agSendNotes: ["Send {n} comment(s) to the agent", "Invia {n} commento/i all'agente", "Enviar {n} comentário(s) ao agente"],
  agClickLine: ["Click a line to comment.", "Clicca una riga per commentare.", "Clique numa linha para comentar."],
  agNoChanges: ["No file edits yet.", "Ancora nessuna modifica ai file.", "Ainda sem edições de arquivo."],
  agSendError: ["Send to an agent", "Invia a un agente", "Mandar para um agente"],
  agFix: ["Find and fix this error.", "Trova e correggi questo errore.", "Ache e corrija este erro."],
  agNotify: ["Windows notification", "Notifica di Windows", "Notificação do Windows"],
  agNotifyHint: ["When an agent finishes or needs your answer.", "Quando un agente finisce o aspetta una risposta.", "Quando um agente termina ou precisa da sua resposta."],
  agSound: ["Sound", "Suono", "Som"], agSoundHint: ["Played at the same moments. Choosing one plays it.", "Suona negli stessi momenti. Scegliendolo lo senti.", "Toca nos mesmos momentos. Ao escolher, você ouve."],
  agMarkdown: ["Format Markdown", "Formatta il Markdown", "Formatar Markdown"],
  agMarkdownHint: ["Shows titles, lists, tables and code of the answers formatted.", "Mostra formattati titoli, elenchi, tabelle e codice delle risposte.", "Mostra formatados os títulos, listas, tabelas e código das respostas."],
  agVolume: ["Volume", "Volume", "Volume"], agVolumeHint: ["Volume of that sound.", "Volume di quel suono.", "Volume desse som."],
  snd_chime: ["Chime", "Scampanellio", "Carrilhão"], snd_bell: ["Bell", "Campana", "Sino"], snd_pop: ["Pop", "Pop", "Pop"], snd_soft: ["Soft", "Delicato", "Suave"], snd_none: ["No sound", "Nessun suono", "Sem som"],
  agDone: ["Finished", "Ha finito", "Terminou"], agNeeds: ["Needs your answer", "Aspetta una risposta", "Precisa da sua resposta"],
  agAttach: ["Attach images (or paste with Ctrl+V, or drag here)", "Allega immagini (o incolla con Ctrl+V, o trascina qui)", "Anexar prints (ou cole com Ctrl+V, ou arraste para cá)"],
  agRemoveShot: ["Remove image", "Rimuovi immagine", "Remover imagem"],
  agOpenShot: ["View image", "Vedi immagine", "Ver imagem"],
  agSend: ["Send", "Invia", "Enviar"],
  agMode: ["Mode", "Modalità", "Modo"], agModel: ["Model", "Modello", "Modelo"], agEffort: ["Effort", "Impegno", "Esforço"],
  m_manual: ["Ask before editing", "Chiedi prima di modificare", "Edição manual"], m_acceptEdits: ["Edit automatically", "Modifica automatica", "Edição automática"],
  m_plan: ["Plan mode", "Modalità piano", "Modo plano"], m_auto: ["Auto mode", "Modalità auto", "Modo automático"],
  agDefault: ["Default", "Predefinito", "Padrão"],
  e_low: ["Low", "Basso", "Baixo"], e_medium: ["Medium", "Medio", "Médio"], e_high: ["High", "Alto", "Alto"], e_xhigh: ["Extra high", "Molto alto", "Extra alto"], e_max: ["Max", "Massimo", "Máximo"],
  agCompact: ["Compact", "Compatta", "Compactar"], agCompacted: ["Conversation compacted.", "Conversazione compattata.", "Conversa compactada."],
  agContext: ["Context", "Contesto", "Contexto"], agFive: ["5-hour limit", "Limite di 5 ore", "Sessão de 5 h"], agWeek: ["Weekly limit", "Limite settimanale", "Semana"],
  agResets: ["resets {x}", "si rinnova {x}", "renova {x}"],
  setting_invalid: ["That option is not available.", "Opzione non disponibile.", "Essa opção não está disponível."],
  agEnded: ["This agent has ended. Start a new one.", "Questo agente è terminato. Avviane uno nuovo.", "Este agente terminou. Crie um novo."],
  agent_missing: ["Claude Code was not found. Install it and try again.", "Claude Code non è stato trovato. Installalo e riprova.", "O Claude Code não foi encontrado. Instale e tente de novo."],
  agent_gone: ["This agent has ended.", "Questo agente è terminato.", "Este agente terminou."],
  image_invalid: ["Use PNG, JPEG, GIF or WebP images of up to 5 MB.", "Usa immagini PNG, JPEG, GIF o WebP fino a 5 MB.", "Use imagens PNG, JPEG, GIF ou WebP de até 5 MB."],
});

const agents = [];

/* --- telling the user ------------------------------------------------------------------------ */
/* notes of each sound: [frequency in Hz, start in s, length in s, waveform] */
const SOUNDS = {
  chime: [[880, 0, .35, "sine"], [1318.5, .13, .5, "sine"]],
  bell: [[1046.5, 0, .9, "triangle"], [2093, 0, .4, "sine"]],
  pop: [[420, 0, .07, "square"], [840, .05, .09, "sine"]],
  soft: [[523.25, 0, .6, "sine"], [659.25, .08, .6, "sine"]],
};
let audio = null;
function playSound() {
  const { agentSound, agentVolume } = state.data.settings;
  const volume = Number(agentVolume) / 100, notes = SOUNDS[agentSound];
  if (!notes || !volume) return;
  audio ??= new AudioContext();
  audio.resume();
  for (const [frequency, start, length, type] of notes) {
    const tone = audio.createOscillator(), gain = audio.createGain(), at = audio.currentTime + start;
    Object.assign(tone, { type });
    tone.frequency.value = frequency;
    gain.gain.setValueAtTime(volume * .35, at);
    gain.gain.exponentialRampToValueAtTime(.0001, at + length);
    tone.connect(gain).connect(audio.destination);
    tone.start(at);
    tone.stop(at + length);
  }
}
function alertUser(a, key) {
  playSound();
  if (state.data.settings.agentNotify === "on") api.windowApi.notify(nameOf(a), t(key));
}
/* the sound just chosen, or the new volume, is heard */
$("setForm").addEventListener("change", e => {
  if (e.target.name === "agentSound" || e.target.name === "agentVolume") setTimeout(playSound);
});
/* what every agent offers; the CLI sends the real list when it starts */
let models = ["default", "opus", "sonnet", "haiku", "fable"].map(value => ({ value, name: value === "default" ? "" : value[0].toUpperCase() + value.slice(1), efforts: ["low", "medium", "high", "xhigh", "max"] }));
let limits = null; /* of the account, as last reported: {five, week} */
const MODES = ["manual", "acceptEdits", "plan", "auto"];
const agentOf = id => agents.find(a => a.id === id);
const projectOfAgent = a => state.data.projects.find(p => p.id === a?.project);
const busy = a => a.status === "working" || a.status === "waiting";
const statusText = a => t("s_" + a.status);
const nameOf = a => a.title || t("newAgent");
/* what a new agent starts with, as chosen on the settings screen */
const agentDefaults = () => {
  const { agentMode, agentModel, agentEffort } = state.data.settings;
  return { mode: agentMode, model: agentModel, effort: agentEffort === "default" ? "" : agentEffort };
};

/* --- attached images: button, Ctrl+V or drag. Kept in memory as data URLs -------------------- */
const hasFiles = e => [...e.dataTransfer?.types || []].includes("Files");
function addShots(list, files, done) {
  const images = [...files].filter(file => file.type.startsWith("image/"));
  Promise.all(images.map(file => new Promise(ready => {
    const reader = new FileReader();
    reader.onload = () => ready(reader.result);
    reader.readAsDataURL(file);
  }))).then(urls => { list.push(...urls); if (urls.length) done(); });
  return images.length;
}
/* Ctrl+V with an image attaches it; with text, the field does what it always does */
function acceptShots(field, area, list, done) {
  field.addEventListener("paste", e => { if (addShots(list, e.clipboardData.files, done)) e.preventDefault(); });
  area.ondragover = e => { if (hasFiles(e)) e.preventDefault(); };
  area.ondrop = e => {
    if (!hasFiles(e)) return;
    e.preventDefault();
    addShots(list, e.dataTransfer.files, done);
  };
}
function attachButton(list, done) {
  return el("button", { type: "button", className: "ag-attach", title: t("agAttach"), ariaLabel: t("agAttach"),
    innerHTML: '<svg viewBox="0 0 16 16"><path d="M2 3h12v10H2zM2 11l3.500-3.500 3 3 2-2L14 12"/><circle cx="10.500" cy="6" r="1"/></svg>',
    onclick: () => {
      const picker = el("input", { type: "file", accept: "image/png,image/jpeg,image/gif,image/webp", multiple: true });
      picker.onchange = () => addShots(list, picker.files, done);
      picker.click();
    } });
}
/* "@name" offers the files of the project; the chosen one is written into the message.
   Returns the field with its list. `refresh()` shows the list again after a redraw. */
function mention(field, folder) {
  const list = el("div", { className: "ag-files", role: "listbox", hidden: true });
  let found = [], chosen = 0, asked = 0;
  const query = () => /(?:^|\s)@([^\s@"]*)$/.exec(field.value.slice(0, field.selectionStart));
  const close = () => { found = []; list.hidden = true; };
  const draw = () => {
    list.hidden = !found.length;
    list.replaceChildren(...found.map((path, i) => el("button", { type: "button", role: "option", ariaSelected: String(i === chosen),
      textContent: path, onmousedown: e => { e.preventDefault(); pick(path); } })));
    list.children[chosen]?.scrollIntoView({ block: "nearest" });
  };
  const pick = path => {
    const end = field.selectionStart, start = end - query()[1].length - 1;
    const text = (path.includes(" ") ? `@"${path}"` : "@" + path) + " ";
    field.value = field.value.slice(0, start) + text + field.value.slice(end);
    field.setSelectionRange(start + text.length, start + text.length);
    close();
    field.dispatchEvent(new Event("input"));
    field.focus();
  };
  const refresh = async () => {
    const match = query(), turn = ++asked;
    const paths = match ? await api.agent.files(folder(), match[1]) : [];
    if (turn !== asked) return; /* an older answer */
    found = paths;
    chosen = 0;
    draw();
  };
  field.addEventListener("input", refresh);
  field.addEventListener("blur", close);
  field.addEventListener("keydown", e => {
    if (list.hidden) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") chosen = (chosen + (e.key === "ArrowDown" ? 1 : found.length - 1)) % found.length;
    else if (e.key === "Enter" || e.key === "Tab") pick(found[chosen]);
    else if (e.key === "Escape") close();
    else return;
    e.preventDefault(); /* Enter must not send, nor Escape close the dialog */
    e.stopPropagation();
    if (!list.hidden) draw();
  });
  return Object.assign(el("div", { className: "ag-mention" }, field, list), { refresh });
}
function viewShot(url) {
  $("agShot").replaceChildren(el("img", { src: url, alt: "" }));
  $("agShot").showModal();
}
$("agShot").onclick = () => $("agShot").close();
/* thumbnails; with onRemove, each one can be taken out */
const shotStrip = (list, onRemove) => el("div", { className: "ag-shots" }, ...list.map((url, i) => el("span", { className: "ag-shot" },
  el("button", { type: "button", title: t("agOpenShot"), ariaLabel: t("agOpenShot"), onclick: () => viewShot(url) }, el("img", { src: url, alt: "" })),
  ...(onRemove ? [el("button", { type: "button", className: "ag-unshot", textContent: "✕", title: t("agRemoveShot"), ariaLabel: t("agRemoveShot"), onclick: () => { list.splice(i, 1); onRemove(); } })] : []))));
/* a file dropped outside an agent must not replace the interface */
window.addEventListener("dragover", e => { if (hasFiles(e)) e.preventDefault(); });
window.addEventListener("drop", e => { if (hasFiles(e)) e.preventDefault(); });

/* --- the agents ------------------------------------------------------------------------------ */
/* false if it could not be sent; the reason is shown */
const titleOf = text => text.split("\n")[0].slice(0, 70);
async function say(a, text, images = []) {
  if (!a.live && !await resume(a)) return false;
  const error = await api.agent.send(a.id, text, images);
  if (error) {
    notify(t(error));
    return false;
  }
  a.lines.push(["info", "> " + text, images]);
  if (!a.title && !text.startsWith("/")) a.title = titleOf(text);
  Object.assign(a, { status: "working", since: Date.now(), stopping: false, pane: "talk" });
  render();
  return true;
}
async function configure(a, key, value) {
  const previous = a[key];
  a[key] = value;
  a.previous = { ...a.previous, [key]: previous };
  const error = await api.agent.configure(a.id, key, value);
  if (error) {
    a[key] = previous;
    notify(t(error));
  }
  render();
}
/* one selector for each setting; `values` are [value, label] */
function choose(label, values, current, change) {
  const select = el("select", { ariaLabel: label, title: label, onchange: e => change(e.target.value) },
    ...values.map(([value, text]) => el("option", { value, textContent: text })));
  select.value = current;
  return select;
}
function settingSelects(settings, change) {
  const efforts = models.find(m => m.value === settings.model)?.efforts ?? models[0].efforts;
  return [
    choose(t("agMode"), MODES.map(mode => [mode, t("m_" + mode)]), settings.mode, value => change("mode", value)),
    choose(t("agModel"), models.map(m => [m.value, m.name || t("agDefault")]), settings.model, value => change("model", value)),
    choose(t("agEffort"), [["", `${t("agEffort")}: ${t("agDefault")}`], ...efforts.map(effort => [effort, t("e_" + effort)])], settings.effort, value => { if (value) change("effort", value); }),
  ];
}
function meter(label, percent, resets) {
  const value = Math.round(Math.min(100, Math.max(0, percent)));
  const when = resets ? new Date(typeof resets === "number" ? resets * 1000 : resets) : null;
  const locale = { en: "en-US", it: "it-IT", pt: "pt-BR" }[state.data.settings.lang];
  const hint = when && !isNaN(when) ? t("agResets", { x: when.toLocaleString(locale, { weekday: "short", hour: "2-digit", minute: "2-digit" }) }) : "";
  const fill = el("i");
  fill.style.width = value + "%";
  return el("span", { className: "ag-meter" + (value >= 80 ? " high" : ""), title: hint }, el("span", { textContent: `${label} ${value}%` }), el("span", { className: "ag-track" }, fill));
}
const limitMeters = () => [limits?.five && meter(t("agFive"), limits.five.percent, limits.five.resets), limits?.week && meter(t("agWeek"), limits.week.percent, limits.week.resets)].filter(Boolean);

/* a process for an agent that has none, going on with its conversation */
async function resume(a) {
  const error = await api.agent.start(a.id, projectOfAgent(a).path, a.session);
  if (error) {
    notify(t(error));
    return false;
  }
  a.live = true;
  for (const [key, initial] of [["mode", "manual"], ["model", "default"], ["effort", ""]]) if (a[key] !== initial) await api.agent.configure(a.id, key, a[key]);
  return true;
}

/* --- kept between runs ----------------------------------------------------------------------- */
/* what goes into data.json, and so into an exported file: the chat without its history */
const SHARED = ["id", "project", "title", "mode", "model", "effort", "fav"];
let importing = false; /* nothing of the old data may be written while another file takes its place */
const KEPT = ["id", "project", "fav", "title", "lines", "changes", "status", "session", "mode", "model", "effort", "context", "draft"];
let saved = null, saveAgentsTimer = null; /* null until loaded: nothing is written over the file before */
async function loadAgents() {
  const list = await api.agent.load() || [];
  agents.push(...list.map(item => restored({ ...item, status: ["review", "idle"].includes(item.status) ? item.status : "stopped" })));
  saved = JSON.stringify(list);
}
async function saveAgents() {
  clearTimeout(saveAgentsTimer);
  if (saved === null || importing) return;
  const shared = agents.map(a => Object.fromEntries(SHARED.map(key => [key, a[key]])));
  if (JSON.stringify(shared) !== JSON.stringify(state.data.agents || [])) {
    state.data.agents = shared;
    save();
  }
  const list = agents.map(a => Object.fromEntries(KEPT.map(key => [key, a[key]])));
  const text = JSON.stringify(list);
  if (text === saved) return;
  saved = text;
  if (await api.agent.save(list)) saved = ""; /* tried again on the next change */
}

async function startAgent(projectId, task, images, choice) {
  const project = state.data.projects.find(p => p.id === projectId);
  const a = { id: uid(), project: projectId, title: titleOf(task), lines: [], changes: [], asks: [],
    status: "working", since: Date.now(), pane: "talk", notes: {}, draft: "", shots: [], live: true, session: "", mode: "manual", model: "default", effort: "", context: null };
  const error = await api.agent.start(a.id, project.path, "");
  if (error) return notify(t(error));
  agents.unshift(a);
  for (const key of ["mode", "model", "effort"]) if (choice[key] !== a[key]) await configure(a, key, choice[key]);
  if (!task && !images.length) a.status = "idle"; /* the chat opens and waits */
  else if (!await say(a, task, images)) return removeAgent(a);
  prefs().view = "agents";
  openAgent(a.id);
  save();
}
function agentEvent(id, event) {
  const a = agentOf(id);
  if (!a) return;
  if (event.type === "text") a.lines.push(["md", event.text]);
  else if (event.type === "tool") a.lines.push(["dim", `● ${event.name}  ${event.detail}`]);
  else if (event.type === "change") a.changes.push(event);
  else if (event.type === "models") models = event.models;
  else if (event.type === "session") a.session = event.id;
  else if (event.type === "usage") limits = event;
  else if (event.type === "context") a.context = event.percent;
  else if (event.type === "mode") a.mode = event.mode;
  else if (event.type === "compacted") a.lines.push(["dim", t("agCompacted")]);
  else if (event.type === "refused") {
    a[event.key] = a.previous?.[event.key] ?? a[event.key];
    notify(event.error || t("setting_invalid"));
  }
  else if (event.type === "ask") {
    if (!a.asks.length) alertUser(a, "agNeeds");
    a.asks.push(event);
  }
  else if (event.type === "unask") a.asks = a.asks.filter(ask => ask.request !== event.request);
  else if (event.type === "done") {
    a.asks = [];
    if (a.stopping) a.lines.push(["dim", t("interrupted")]);
    else if (!event.ok) a.lines.push(["err", t("stFail")]);
    a.status = a.stopping || !event.ok ? "stopped" : "review";
    if (!a.stopping) alertUser(a, event.ok ? "agDone" : "stFail");
  } else if (event.type === "exit") {
    a.asks = [];
    a.live = false;
    if (event.error.includes("No conversation found")) a.session = "";
    a.status = "stopped";
    a.lines.push(["err", event.error || t("agEnded")]);
  }
  if (a.asks.length) a.status = "waiting";
  else if (a.status === "waiting") a.status = "working";
  render();
}
apiReady.then(() => api.agent.event.connect(agentEvent));

async function answer(a, allowed) {
  const ask = a.asks.shift();
  a.lines.push(["", `● ${t(allowed ? "agAllowed" : "agDenied")}: ${ask.name}  ${ask.detail}`]);
  a.status = a.asks.length ? "waiting" : "working";
  render();
  const error = await api.agent.answer(a.id, ask.request, allowed);
  if (error) notify(t(error));
}
function stopAgent(a) {
  a.stopping = true;
  a.asks = [];
  api.agent.interrupt(a.id);
  render();
}
function openAgent(id) {
  if (!tabOf(id)) addTab({ id, kind: "agent" });
  go(id);
  call(tabOf(id), "focus");
}
function removeAgent(a) {
  api.agent.close(a.id);
  if (tabOf(a.id)) removeTab(a.id);
  agents.splice(agents.indexOf(a), 1);
}
/* called by render(): agents of removed projects end, and their tabs show what they are doing */
function syncAgents() {
  for (const a of [...agents]) if (!projectOfAgent(a)) removeAgent(a);
  for (const tab of tabs) {
    const a = tab.kind === "agent" && agentOf(tab.id);
    if (a) tab.state = busy(a) ? "run" : a.status === "stopped" ? "fail" : "idle";
  }
}

/* --- the tab of one agent -------------------------------------------------------------------- */
const diffSize = a => {
  const all = a.changes.flatMap(change => change.lines);
  return `+${all.filter(line => line[0] === "+").length} −${all.filter(line => line[0] === "-").length}`;
};
function changesOf(a, box, body) {
  if (!a.changes.length) return body.append(el("div", { className: "dim", textContent: t("agNoChanges") }));
  body.append(el("div", { className: "dim", textContent: t("agClickLine") }));
  a.changes.forEach((change, n) => {
    const file = el("section", { className: "ag-file" }, el("h3", { textContent: change.file }));
    change.lines.forEach(([sign, text], i) => {
      const key = n + ":" + i;
      file.append(el("button", { className: "ag-line " + (sign === "+" ? "add" : sign === "-" ? "del" : ""), textContent: sign + " " + text,
        onclick: () => { a.notes[key] ??= { file: change.file, line: text, text: "" }; render(); box.querySelector(`[data-k="${key}"]`)?.focus(); } }));
      if (!a.notes[key]) return;
      const input = el("input", { value: a.notes[key].text, placeholder: t("agComment"), ariaLabel: t("agComment"),
        oninput: e => a.notes[key].text = e.target.value, onchange: () => render() });
      input.dataset.k = key;
      file.append(el("div", { className: "ag-note" }, input));
    });
    body.append(file);
  });
  const notes = Object.values(a.notes).filter(note => note.text);
  if (notes.length) body.append(el("button", { className: "solid", textContent: t("agSendNotes", { n: notes.length }),
    onclick: async () => { if (await say(a, notes.map(note => `${note.file}, "${note.line.trim()}": ${note.text}`).join("\n"))) a.notes = {}; } }));
}
function drawAgent(tab, box) {
  const a = agentOf(tab.id), project = projectOfAgent(a);
  const focused = box.contains(document.activeElement) ? document.activeElement.dataset.k : null;
  const old = box.querySelector(".ag-body"), stick = !old || old.scrollHeight - old.scrollTop - old.clientHeight < 40, at = old?.scrollTop;
  const pane = (key, label) => el("button", { textContent: label, className: a.pane === key ? "on" : "", onclick: () => { a.pane = key; render(); } });
  const bar = el("div", { className: "seg" }, pane("talk", t("agTalk")), pane("diff", t("agChanges", { n: a.changes.length })),
    el("button", { textContent: t("agRemove"), className: "quiet right", onclick: () => askRemove(a) }));
  const body = el("div", { className: "ag-body" });
  if (a.pane === "talk") body.append(...a.lines.map(([cls, text, images]) => cls === "md" && state.data.settings.agentMarkdown === "on" ? markdown(text)
    : el("div", { className: cls }, text, ...(images?.length ? [shotStrip(images)] : []))));
  else changesOf(a, box, body);
  const parts = [el("div", { className: "ag-head" }, el("h2", { textContent: nameOf(a) }),
    el("p", { textContent: `Claude Code  ·  ${project.name}  ·  ${diffSize(a)}` }), bar), body];
  if (a.asks.length) {
    const ask = a.asks[0];
    parts.push(el("div", { className: "ag-ask" },
      el("span", {}, t("agWants", { x: ask.name }) + " ", el("code", { textContent: ask.detail })),
      el("button", { className: "solid", textContent: t("agAllow"), onclick: () => answer(a, true) }),
      el("button", { className: "quiet", textContent: t("agDeny"), onclick: () => answer(a, false) })));
  }
  box.ondragover = box.ondrop = null;
  const usage = [a.context !== null && meter(t("agContext"), a.context), ...limitMeters()].filter(Boolean);
  if (usage.length) parts.push(el("div", { className: "ag-usage" }, ...usage));
  const input = el("input", { value: a.draft, placeholder: t("agSay"), ariaLabel: t("agSay"), oninput: e => a.draft = e.target.value });
  input.dataset.k = "reply";
  const field = mention(input, () => project.path);
  const redraw = () => { render(); box.querySelector('[data-k="reply"]')?.focus(); };
  const submit = async () => {
    const text = a.draft.trim(), images = [...a.shots];
    if ((!text && !images.length) || a.sending) return;
    a.sending = true;
    a.draft = "";
    a.shots.length = 0;
    /* what could not be sent goes back to the composer */
    if (!await say(a, text, images)) { a.draft = text; a.shots.push(...images); render(); }
    a.sending = false;
  };
  input.onkeydown = e => { if (e.key === "Enter" && !e.defaultPrevented) submit(); };
  /* one box: the message on top, what goes with it below */
  const tools = el("div", { className: "ag-tools" }, ...settingSelects(a, (key, value) => configure(a, key, value)),
    el("button", { type: "button", textContent: t("agCompact"), disabled: busy(a), onclick: () => say(a, "/compact") }));
  parts.push(el("div", { className: "ag-composer" }, el("div", { className: "ag-reply" },
    ...(a.shots.length ? [shotStrip(a.shots, redraw)] : []), field, attachButton(a.shots, redraw), tools,
    el("button", { type: "button", className: "solid", textContent: t("agSend"), onclick: submit }))));
  acceptShots(input, box, a.shots, redraw);
  box.replaceChildren(...parts);
  body.scrollTop = stick && a.pane === "talk" ? body.scrollHeight : at || 0;
  if (focused) box.querySelector(`[data-k="${focused}"]`)?.focus();
  if (focused === "reply") box.querySelector(".ag-composer .ag-mention")?.refresh();
}
registerView("agent", {
  create: () => el("div", { className: "agent" }),
  update: drawAgent,
  focus: (tab, element) => element.querySelector('[data-k="reply"]')?.focus(),
  status: tab => `${statusText(agentOf(tab.id))}, Claude Code`,
});

/* --- new agent ------------------------------------------------------------------------------- */
function newAgent(projectId, task = "") {
  if (!state.data.projects.length) return editProject();
  const box = $("agDialog");
  const project = el("select", {}, ...state.data.projects.map(p => el("option", { value: p.id, textContent: p.name })));
  project.value = projectId || state.data.projects[0].id;
  const area = el("textarea", { value: task });
  const shots = [], preview = el("div");
  const choice = agentDefaults();
  const options = el("div", { className: "ag-options" });
  const drawOptions = () => options.replaceChildren(...settingSelects(choice, (key, value) => { choice[key] = value; drawOptions(); }));
  drawOptions();
  const redraw = () => preview.replaceChildren(shotStrip(shots, redraw));
  const form = el("form", { method: "dialog" }, el("h2", { textContent: t("newAgent") }),
    el("label", {}, el("span", { textContent: t("agTask") }), mention(area, () => state.data.projects.find(p => p.id === project.value).path)),
    el("div", { className: "ag-pick" }, attachButton(shots, redraw), el("span", { className: "ag-none", textContent: t("agAttach") })),
    preview,
    el("label", {}, el("span", { textContent: t("project") }), project),
    options,
    el("p", { className: "ag-none", textContent: t("agHint") }),
    el("div", { className: "buttons" }, el("button", { type: "button", textContent: t("cancel"), onclick: () => box.close() }), el("button", { className: "primary", textContent: t("agStart") })));
  form.onsubmit = () => {
    startAgent(project.value, area.value.trim(), [...shots], choice);
  };
  acceptShots(area, form, shots, redraw);
  box.replaceChildren(form);
  box.showModal();
}

/* --- side bar, home and top bar -------------------------------------------------------------- */
function agentRow(a) {
  const commit = keep => {
    if (renaming !== a.id) return;
    const name = $("tree").querySelector("input").value.trim();
    if (keep && name) a.title = name;
    renaming = null;
    render();
  };
  let label = el("span", { className: "label", title: nameOf(a) }, el("span", { textContent: nameOf(a) }), el("small", { textContent: statusText(a) }));
  if (renaming === a.id) {
    label = el("input", { value: nameOf(a), ariaLabel: t("menuRename"), onclick: e => e.stopPropagation(), onblur: () => commit(true) });
    label.onkeydown = e => {
      if (e.key === "Enter") { e.preventDefault(); commit(true); }
      if (e.key === "Escape") commit(false);
    };
  }
  const node = row("item ag-row " + a.status + (a.id === active ? " on" : ""), () => openAgent(a.id),
    el("span", { className: "lead", textContent: "✦" }), label);
  if (busy(a)) node.append(iconButton("stop", t("halt") + ": " + nameOf(a), () => stopAgent(a)));
  return withMenu(node, () => [
    [t("menuRename"), () => { renaming = a.id; render(); }],
    [t(a.fav ? "menuUnfav" : "menuFav"), () => { a.fav = !a.fav; render(); }],
    [t("menuCopy"), () => duplicateAgent(a)],
    [t("menuDelete"), () => askRemove(a), true],
  ]);
}
const agentRows = p => agents.filter(a => a.project === p.id).map(agentRow);
const askRemove = a => { if (confirm(t("agAskRemove", { x: nameOf(a) }))) { removeAgent(a); render(); } };
/* a chat that has no process yet: it starts with its first message */
const restored = item => ({ title: "", mode: "manual", model: "default", effort: "", fav: false, session: "", lines: [], changes: [], context: null, draft: "",
  status: "idle", ...item, asks: [], notes: {}, shots: [], pane: "talk", since: Date.now(), live: false });
/* the same project and settings, with an empty conversation */
function duplicateAgent({ project, title, mode, model, effort }) {
  const copy = restored({ id: uid(), project, title: title && title + " (2)", mode, model, effort });
  agents.unshift(copy);
  openAgent(copy.id);
}
/* the chats named in an imported file come back, without their history */
function restoreAgents() {
  for (const item of Array.isArray(state.data.agents) ? state.data.agents : []) {
    if (!item || typeof item.id !== "string" || typeof item.project !== "string") continue;
    const same = agentOf(item.id), settings = Object.fromEntries(SHARED.filter(key => key in item).map(key => [key, item[key]]));
    if (same) Object.assign(same, settings);
    else agents.push(restored(settings));
  }
}

function agentBoard() {
  const card = a => {
    const time = el("span", { textContent: a.status === "working" ? uptime(a.since) : statusText(a) });
    if (a.status === "working") time.dataset.since = a.since;
    return el("button", { className: "ag-card", onclick: () => openAgent(a.id) },
      el("strong", { textContent: nameOf(a) }),
      el("span", { textContent: `${projectOfAgent(a).name} · ${diffSize(a)}` }), time,
      el("code", { textContent: a.asks.length ? a.asks[0].detail : (a.lines.at(-1)?.[1] || "").replace(/[#*`]+\s?/g, "") }));
  };
  return el("div", { className: "ag-wrap" },
    el("div", { className: "ag-top" }, el("div", { className: "ag-usage" }, ...limitMeters()),
      el("button", { className: "solid", textContent: "+ " + t("newAgent"), onclick: () => newAgent() })),
    el("div", { className: "ag-board" }, ...["waiting", "working", "review", "stopped"].map(key => {
      const list = agents.filter(a => a.status === key || (key === "waiting" && a.status === "idle"));
      return el("section", { className: `ag-col ${key === "stopped" ? "closed" : key}` },
        el("h2", {}, t("s_" + key), el("span", { className: "pill", textContent: list.length })),
        ...(list.length ? list.map(card) : [el("p", { className: "ag-none", textContent: t("agEmpty") })]));
    })));
}

/* the button of the top bar counts the agents waiting for an answer */
function renderAgentButton() {
  const button = $("agButton");
  button.title = button.ariaLabel = t("agents");
  button.querySelector("b")?.remove();
  const waiting = agents.filter(a => a.status === "waiting").length;
  if (waiting) button.append(el("b", { textContent: waiting }));
  /* render() follows every change */
  clearTimeout(saveAgentsTimer);
  saveAgentsTimer = setTimeout(saveAgents, 500);
}
actions.agents = () => { prefs().view = "agents"; go(null); save(); };
