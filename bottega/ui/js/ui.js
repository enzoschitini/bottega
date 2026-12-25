/* Pieces shared by the screens: context menu, tool dialog, clipboard and line icons. */
addText({
  close2: ["Close", "Chiudi", "Fechar"],
  more: ["More actions", "Altre azioni", "Mais ações"],
});

const ICONS = {
  play: "M5 3.5l7 4.5-7 4.5z", again: "M13 8a5 5 0 1 1-1.6-3.7M13 2.5V5h-2.5",
  more: "M3.5 8h.01M8 8h.01M12.500 8h.01", plus: "M8 3v10M3 8h10", stop: "M4.500 4.500h7v7h-7z",
  terminal: "M3 4l4 4-4 4M8.500 12h4.500",
  collapse: "M4.500 2.500L8 6l3.500-3.500M4.500 13.500L8 10l3.500 3.500",
  expand: "M4.500 6L8 2.500 11.500 6M4.500 10L8 13.500l3.500-3.500",
  folder: "M1.500 4.500A1.500 1.500 0 0 1 3 3h3l1.500 1.500H13A1.500 1.500 0 0 1 14.500 6v5.500A1.500 1.500 0 0 1 13 13H3a1.500 1.500 0 0 1-1.500-1.500z",
};
const icon = name => `<svg viewBox="0 0 16 16"><path d="${ICONS[name]}"/></svg>`;
/* an icon button that does not trigger the row it sits in */
function iconButton(name, title, fn, className = "") {
  return el("button", { className: ("act i-" + name + " " + className).trim(), title, ariaLabel: title, innerHTML: icon(name),
    onclick: e => { e.stopPropagation(); fn(e.currentTarget); } });
}
const button = (label, onclick, className = "") => el("button", { type: "button", textContent: label, className, onclick });

/* menu of the three dots, also opened by the right button */
const closeMenu = () => document.querySelector(".menu")?.remove();
function openMenu(x, y, entries) {
  closeMenu();
  const box = el("div", { className: "menu", role: "menu" }, ...entries.filter(Boolean).map(([label, fn, danger]) =>
    el("button", { role: "menuitem", textContent: label, className: danger ? "danger" : "", onclick: () => { closeMenu(); fn(); } })));
  document.body.append(box);
  box.style.left = Math.max(8, Math.min(x, innerWidth - box.offsetWidth - 8)) + "px";
  box.style.top = Math.max(8, Math.min(y, innerHeight - box.offsetHeight - 8)) + "px";
  box.firstChild.focus();
}
document.addEventListener("pointerdown", e => { if (!e.target.closest(".menu")) closeMenu(); });
document.addEventListener("keydown", e => { if (e.key === "Escape") closeMenu(); });
function withMenu(node, entries) {
  node.append(iconButton("more", t("more"), at => {
    const box = at.getBoundingClientRect();
    openMenu(box.left, box.bottom + 4, entries());
  }));
  node.oncontextmenu = e => { e.preventDefault(); openMenu(e.clientX, e.clientY, entries()); };
  return node;
}

/* one dialog for the project tools and the error notebook */
function toolDialog(title, text, body, buttons = []) {
  const box = $("toolDialog");
  box.replaceChildren(
    el("h2", { textContent: title }),
    el("p", { textContent: text }),
    ...body,
    el("div", { className: "buttons" }, ...buttons, button(t("close2"), () => box.close())));
  if (!box.open) box.showModal();
}

function copyText(text) {
  const fallback = () => {
    const area = el("textarea", { value: text });
    (document.querySelector("dialog[open]") || document.body).append(area);
    area.select();
    document.execCommand("copy");
    area.remove();
  };
  if (navigator.clipboard) navigator.clipboard.writeText(text).catch(fallback);
  else fallback();
}
