/* Settings screen: it covers the content area, and every change is applied and saved at once.
   The tabs stay underneath, so no terminal is created again. */
addText({
  maximize: ["Maximize", "Ingrandisci", "Maximizar"],
  setClose: ["Close settings (Esc)", "Chiudi le impostazioni (Esc)", "Fechar as configurações (Esc)"],
  setGeneral: ["General", "Generali", "Geral"],
  setAppearance: ["Appearance", "Aspetto", "Aparência"],
  setStatusBar: ["Status bar", "Barra di stato", "Barra de status"],
  setData: ["Data", "Dati", "Dados"],
  setLanguageHint: ["Language of the interface. Your own texts are not translated.", "Lingua dell'interfaccia. I tuoi testi non vengono tradotti.",
    "Idioma da interface. Os seus textos não são traduzidos."],
  setShellHint: ["Used by new terminals and new commands.", "Usato dai nuovi terminali e dai nuovi comandi.", "Usado por novos terminais e novos comandos."],
  setOnCloseHint: ["What the close button and Alt+F4 do.", "Cosa fanno il pulsante di chiusura e Alt+F4.", "O que fazem o botão de fechar e o Alt+F4."],
  setThemeHint: ["Colors of the whole application.", "Colori di tutta l'applicazione.", "Cores do aplicativo inteiro."],
  setSizeHint: ["Size of the letters in the terminals.", "Dimensione dei caratteri nei terminali.", "Tamanho das letras nos terminais."],
  setRadius: ["Corner roundness", "Arrotondamento degli angoli", "Arredondamento dos cantos"],
  setRadiusHint: ["How round the corners of the window are. A maximized window has square corners.",
    "Quanto sono arrotondati gli angoli della finestra. Una finestra ingrandita ha angoli retti.",
    "O quanto os cantos da janela são arredondados. A janela maximizada tem cantos retos."],
  setSquare: ["Square", "Retti", "Retos"],
  setSlight: ["Slight", "Leggero", "Leve"],
  setMedium: ["Medium", "Medio", "Médio"],
  setRound: ["Round", "Arrotondato", "Arredondado"],
  setRounder: ["Very round", "Molto arrotondato", "Bem arredondado"],
  setControls: ["Window buttons", "Pulsanti della finestra", "Botões da janela"],
  setControlsHint: ["Style and side of the minimize, maximize and close buttons.", "Stile e lato dei pulsanti riduci, ingrandisci e chiudi.",
    "Estilo e lado dos botões de minimizar, maximizar e fechar."],
  setMac: ["macOS (dots on the left)", "macOS (pallini a sinistra)", "macOS (bolinhas à esquerda)"],
  setWindows: ["Windows (on the right)", "Windows (a destra)", "Windows (à direita)"],
  setCpu: ["Processor use", "Uso del processore", "Uso do processador"],
  setCpuHint: ["Shows the CPU percentage.", "Mostra la percentuale di CPU.", "Mostra o percentual de CPU."],
  setMem: ["Memory use", "Uso della memoria", "Uso da memória"],
  setMemHint: ["Shows the percentage of memory in use.", "Mostra la percentuale di memoria in uso.", "Mostra o percentual de memória em uso."],
  setGpu: ["Graphics card use", "Uso della scheda grafica", "Uso da placa gráfica"],
  setGpuHint: ["Shows the graphics processing percentage.", "Mostra la percentuale di elaborazione grafica.", "Mostra o percentual de processamento gráfico."],
  setAwake: ["Coffee cup", "Tazzina di caffè", "Xícara de café"],
  setAwakeHint: ["A button that keeps the screen on while a long command runs.", "Un pulsante che tiene lo schermo acceso durante un comando lungo.",
    "Um botão que mantém a tela ligada enquanto um comando demorado roda."],
  setExportHint: ["Saves projects and settings to a file you choose.", "Salva progetti e impostazioni in un file a tua scelta.",
    "Salva projetos e configurações em um arquivo à sua escolha."],
  setImportHint: ["Replaces all current data with that of a file. Nothing is run.", "Sostituisce tutti i dati con quelli di un file. Non viene eseguito nulla.",
    "Substitui todos os dados pelos de um arquivo. Nada é executado."],
});
function fillShells(select, extra) {
  const names = extra && !state.shells.includes(extra) ? [...state.shells, extra] : state.shells;
  select.replaceChildren(...names.map(name => el("option", { textContent: name })));
}
function applySettings() {
  const settings = state.data.settings, root = document.documentElement;
  root.lang = settings.lang === "pt" ? "pt-BR" : settings.lang;
  root.dataset.theme = settings.theme;
  root.dataset.controls = settings.controls;
  root.style.setProperty("--term-size", settings.size + "px");
  root.style.setProperty("--radius", settings.radius + "px");
  for (const n of document.querySelectorAll("[data-t]")) n.textContent = t(n.dataset.t);
  for (const n of document.querySelectorAll("[data-tt]")) n.title = n.ariaLabel = t(n.dataset.tt);
  for (const n of document.querySelectorAll("[data-tp]")) n.placeholder = t(n.dataset.tp);
  if (settingsOpen()) fillSettings(); /* also changed from outside the screen (theme button) */
  api.windowApi.applySettings(settings);
  document.dispatchEvent(new CustomEvent("settingschange"));
}
/* called by the application: a maximized window has square corners */
function setMaximized(on) {
  document.documentElement.classList.toggle("maximized", !!on);
}

const settingsOpen = () => !$("setDialog").hidden;
function fillSettings() {
  const settings = state.data.settings;
  for (const field of $("setForm").elements) {
    if (!(field.name in settings)) continue;
    if (field.type === "checkbox") field.checked = settings[field.name] === "on";
    else field.value = settings[field.name];
  }
}
/* what is underneath can be neither clicked nor focused */
function coverContent(covered) {
  $("setDialog").hidden = !covered;
  $("home").inert = $("views").inert = covered;
}
function openSettings() {
  const settings = state.data.settings;
  /* a default terminal that is no longer installed (imported data, uninstalled Git) */
  if (state.shells.length && !state.shells.includes(settings.shell)) {
    settings.shell = state.shells[0];
    save();
  }
  fillShells($("setForm").elements.shell);
  fillSettings();
  if (settingsOpen()) return;
  closeMenu();
  coverContent(true);
  $("setDialog").scrollTop = 0;
  $("setDialog").focus();
}
/* back to where the user was */
function closeSettings() {
  if (!settingsOpen()) return;
  coverContent(false);
  if (currentTab()) call(currentTab(), "focus");
}

/* sidebar.js closes the screen after an import as if it were a dialog */
Object.defineProperty($("setDialog"), "open", { get: settingsOpen });
$("setDialog").close = closeSettings;

$("setClose").onclick = closeSettings;
$("setForm").onsubmit = e => e.preventDefault();
$("setForm").onchange = e => {
  const field = e.target;
  state.data.settings[field.name] = field.type === "checkbox" ? (field.checked ? "on" : "off") : field.value;
  applySettings();
  save();
};

/* Going to a tab or to the home page, by any route, goes through go(): it leaves the screen. */
const goToTab = go;
go = (...args) => {
  if (settingsOpen()) coverContent(false);
  goToTab(...args);
};
/* a click on a project of the side bar does not go anywhere, but it chooses something else */
$("tree").addEventListener("click", e => {
  if (e.target.closest(".row.project") && !e.target.closest("button")) closeSettings();
}, true);
/* Esc: what is on top of the screen (dialog, menu, name being typed) is closed first */
window.addEventListener("keydown", e => {
  if (e.key !== "Escape" || !settingsOpen() || document.querySelector("dialog[open], .menu") || e.target.closest?.("#tree input")) return;
  e.preventDefault();
  closeSettings();
}, true);
