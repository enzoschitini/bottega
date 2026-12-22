/* Settings screen. */
function fillShells(select, extra) {
  const names = extra && !state.shells.includes(extra) ? [...state.shells, extra] : state.shells;
  select.replaceChildren(...names.map(name => el("option", { textContent: name })));
}
function applySettings() {
  const settings = state.data.settings, root = document.documentElement;
  root.lang = settings.lang === "pt" ? "pt-BR" : settings.lang;
  root.dataset.theme = settings.theme;
  root.style.setProperty("--term-size", settings.size + "px");
  for (const n of document.querySelectorAll("[data-t]")) n.textContent = t(n.dataset.t);
  for (const n of document.querySelectorAll("[data-tt]")) n.title = n.ariaLabel = t(n.dataset.tt);
  for (const n of document.querySelectorAll("[data-tp]")) n.placeholder = t(n.dataset.tp);
  api.windowApi.applySettings(settings);
  document.dispatchEvent(new CustomEvent("settingschange"));
}
function openSettings() {
  const form = $("setForm"), settings = state.data.settings;
  /* a default terminal that is no longer installed (imported data, uninstalled Git) */
  if (state.shells.length && !state.shells.includes(settings.shell)) {
    settings.shell = state.shells[0];
    save();
  }
  fillShells(form.elements.shell);
  for (const key in settings) if (form.elements[key]) form.elements[key].value = settings[key];
  $("setDialog").showModal();
}
$("setForm").onchange = e => {
  state.data.settings[e.target.name] = e.target.value;
  applySettings();
  save();
};
