/* PLACEHOLDER VIEW for request tabs, to be replaced by the requests front. */
registerView("request", {
  create(tab) {
    const send = el("button", { className: "send", title: "Ctrl+Enter", onclick: () => this.submit(tab) });
    send.dataset.t = "send";
    send.textContent = t("send");
    return el("div", { className: "api" }, el("div", { className: "req" }, el("div", { className: "line" }, el("span", { className: "grow" }), send)),
      el("div", { className: "res" }, el("pre")));
  },
  update(tab, element) {
    const { item, project } = findItem(tab.id);
    element.querySelector(".grow").textContent = `${item.method} ${resolveUrl(item, project)}`;
    element.querySelector("pre").textContent = tab.response ? tab.response.error ?? tab.response.body : t(tab.state === "run" ? "sending" : "sendHint");
  },
  submit(tab) {
    const { item, project } = findItem(tab.id);
    tab.state = "run";
    delete tab.response;
    render();
    api.http.send(tab.id, { ...item, base: project.base });
  },
  status(tab) {
    return tab.state === "run" ? t("sending") : tab.response?.status ? `${t("response")} ${tab.response.status}` : t(tab.response ? "noAnswer" : "notSent");
  },
  destroy() {},
});
apiReady.then(() => api.http.response.connect((rid, response) => {
  const tab = tabOf(rid);
  if (!tab) return;
  tab.response = response;
  tab.state = response.status < 400 ? "done" : "fail";
  render();
}));
