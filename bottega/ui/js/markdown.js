/* The part of Markdown that answers use, as DOM nodes. Text only ever goes in as text: nothing
   of what is read can become markup, run, or load anything. Links are shown, not followed. */
const MD_INLINE = /`([^`]+)`|\*\*(.+?)\*\*|~~(.+?)~~|\*([^\s*](?:[^*]*[^\s*])?)\*|\[([^\]]+)\]\(([^)\s]+)\)/;
function mdInline(text) {
  const nodes = [];
  for (let found; (found = MD_INLINE.exec(text)); text = text.slice(found.index + found[0].length)) {
    const [, code, strong, struck, italic, label, url] = found;
    nodes.push(text.slice(0, found.index),
      code !== undefined ? el("code", { textContent: code })
      : strong !== undefined ? el("strong", {}, ...mdInline(strong))
      : struck !== undefined ? el("del", {}, ...mdInline(struck))
      : italic !== undefined ? el("em", {}, ...mdInline(italic))
      : el("span", { className: "md-link", title: url }, ...mdInline(label)));
  }
  nodes.push(text);
  return nodes;
}
const MD_ITEM = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/;
const MD_START = /^(\s*(```|#{1,6}\s|>|([-*+]|\d+[.)])\s)|(-{3,}|\*{3,})\s*$)/;
const mdCells = line => line.trim().replace(/^\||\|$/g, "").split("|").map(cell => cell.trim());
function markdown(text) {
  const lines = String(text).replace(/\r/g, "").split("\n");
  const out = el("div", { className: "md" });
  let i = 0;
  const take = test => {
    const taken = [];
    while (i < lines.length && test(lines[i])) taken.push(lines[i++]);
    return taken;
  };
  while (i < lines.length) {
    const line = lines[i];
    let found;
    if (!line.trim()) i++;
    else if (/^\s*```/.test(line)) {
      i++;
      const code = take(next => !/^\s*```\s*$/.test(next));
      i++;
      out.append(el("pre", {}, el("code", { textContent: code.join("\n") })));
    } else if ((found = /^(#{1,6})\s+(.*)$/.exec(line))) {
      i++;
      out.append(el("h" + Math.min(6, found[1].length + 2), {}, ...mdInline(found[2])));
    } else if (/^\s*(-{3,}|\*{3,})\s*$/.test(line)) {
      i++;
      out.append(el("hr"));
    } else if (line.includes("|") && /^\s*\|?[\s:-]*-[\s|:-]*$/.test(lines[i + 1] || "")) {
      const head = mdCells(line);
      i += 2;
      const rows = take(next => next.includes("|")).map(mdCells);
      const row = (cells, tag) => el("tr", {}, ...cells.map(cell => el(tag, {}, ...mdInline(cell))));
      out.append(el("div", { className: "md-table" }, el("table", {}, el("thead", {}, row(head, "th")), el("tbody", {}, ...rows.map(cells => row(cells, "td"))))));
    } else if (/^\s*>/.test(line)) {
      const quoted = take(next => /^\s*>/.test(next)).map(next => next.replace(/^\s*>\s?/, ""));
      out.append(el("blockquote", {}, ...markdown(quoted.join("\n")).childNodes));
    } else if (MD_ITEM.test(line)) {
      /* one list per indentation: deeper items go inside the item above */
      const open = [];
      for (const item of take(next => MD_ITEM.test(next) || /^\s{2,}\S/.test(next))) {
        const match = MD_ITEM.exec(item);
        if (!match) { open.at(-1).list.lastChild.append(" ", ...mdInline(item.trim())); continue; }
        const [, indent, mark, content] = match;
        while (open.length > 1 && indent.length < open.at(-1).indent) open.pop();
        if (!open.length || indent.length > open.at(-1).indent) {
          const list = el(/\d/.test(mark) ? "ol" : "ul");
          if (list.tagName === "OL") list.start = parseInt(mark, 10);
          (open.length ? open.at(-1).list.lastChild : out).append(list);
          open.push({ indent: indent.length, list });
        }
        open.at(-1).list.append(el("li", {}, ...mdInline(content)));
      }
    } else {
      i++;
      const rest = take(next => next.trim() && !MD_START.test(next));
      const paragraph = el("p");
      [line, ...rest].forEach((part, n) => paragraph.append(...(n ? [el("br")] : []), ...mdInline(part)));
      out.append(paragraph);
    }
  }
  return out;
}
