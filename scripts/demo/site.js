/* Talks to the landing page that holds the demo: language and theme, and the four missions. */
const progress = [false, false, false, false];
function tellSite() {
  const tests = allCommands().find(x => x.item.name === "Run the tests");
  progress[0] ||= tabOf(tests?.item.id)?.state === "fail";
  progress[2] ||= tabs.some(tab => tab.kind === "request" && tab.response?.status === 200);
  progress[3] ||= active === null && prefs().view === "metrics";
  parent.missions?.(progress);
}
(function ready() {
  if (!window.appReady) return setTimeout(ready, 20);
  if (innerWidth <= 600) $("app").classList.add("closed"); /* narrow screens start without the side bar */
  $("tree").addEventListener("click", e => {
    if (innerWidth <= 600 && e.target.closest(".row") && !e.target.closest("button")) $("app").classList.add("closed");
  }, true);
  const report = showReport, draw = render;
  showReport = found => { report(found); progress[1] = true; tellSite(); };
  render = () => { draw(); tellSite(); };
  window.siteSync = (lang, theme) => {
    Object.assign(state.data.settings, { lang, theme });
    applySettings();
    render();
  };
  render();
})();
