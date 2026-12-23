/* The items at the right of the status bar: how busy the computer is, and the coffee cup that
   keeps the screen on. tabs.js writes #statusL and #statusR; #statusBar is only ours. */
addText({
  sbCpu: ["Processor", "Processore", "Processador"],
  sbMem: ["Memory", "Memoria", "Memória"],
  sbGpu: ["Graphics card", "Scheda grafica", "Placa gráfica"],
  sbAwakeOff: ["Keep the screen on", "Tieni lo schermo acceso", "Manter a tela ligada"],
  sbAwakeOn: ["The screen is being kept on. Click to turn this off.", "Lo schermo resta acceso. Clicca per disattivare.",
    "A tela está sendo mantida ligada. Clique para desativar."],
  sbAwakeFailed: ["Could not keep the screen on.", "Impossibile tenere lo schermo acceso.", "Não foi possível manter a tela ligada."],
});
let STATS_EVERY_MS = 2000;
const METRICS = { cpu: "sbCpu", mem: "sbMem", gpu: "sbGpu" };
let statsTimer = null, statsBusy = false, lastStats = {};
/* not saved: the screen is never kept on just because it was the last time */
let awake = false, awakeBusy = false;

const statusItem = name => document.querySelector(`#statusBar [data-item="${name}"]`);
const wantsStats = () => Object.keys(METRICS).some(name => state.data.settings[name] === "on");

function paintStats() {
  for (const [name, key] of Object.entries(METRICS)) {
    const item = statusItem(name), value = lastStats[name];
    const text = typeof value === "number" ? Math.round(value) + "%" : "–";
    item.querySelector(".value").textContent = text;
    item.title = t(key);
    item.ariaLabel = `${t(key)}: ${text}`;
  }
}
/* one call at a time: the next one is only scheduled after the answer */
async function pollStats() {
  statsTimer = null;
  statsBusy = true;
  try {
    lastStats = await api.system.stats() || {};
    paintStats();
  } finally {
    statsBusy = false;
    if (wantsStats()) statsTimer = setTimeout(pollStats, STATS_EVERY_MS);
  }
}
function paintAwake() {
  const cup = $("awakeBtn");
  cup.setAttribute("aria-pressed", String(awake));
  cup.title = cup.ariaLabel = t(awake ? "sbAwakeOn" : "sbAwakeOff");
}
async function setAwake(wanted) {
  if (awakeBusy) return;
  awakeBusy = true;
  try {
    awake = !!await api.system.keepAwake(wanted);
    if (wanted && !awake) notify(t("sbAwakeFailed"));
  } finally {
    awakeBusy = false;
    paintAwake();
  }
  /* the cup was hidden while the answer was on its way */
  if (awake && state.data.settings.awake !== "on") await setAwake(false);
}
function renderStatusBar() {
  for (const name of [...Object.keys(METRICS), "awake"]) statusItem(name).hidden = state.data.settings[name] !== "on";
  paintStats();
  paintAwake();
  /* without the cup there would be no way to turn it off */
  if (awake && state.data.settings.awake !== "on") setAwake(false);
  if (!wantsStats()) {
    clearTimeout(statsTimer);
    statsTimer = null;
  } else if (statsTimer === null && !statsBusy) pollStats();
}
$("awakeBtn").onclick = () => setAwake(!awake);
document.addEventListener("settingschange", renderStatusBar);
