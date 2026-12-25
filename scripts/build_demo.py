"""Puts the application, as it is now, inside the demo of the landing page.

    python scripts/build_demo.py

The interface of ``bottega/ui`` is inlined into one page, with ``scripts/demo/mock.js`` in the
place of the Python bridges, and written into the ``appSource`` block of ``index.html``.
Run it again after changing the interface.
"""

import base64
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UI, DEMO, PAGE = ROOT / "bottega" / "ui", ROOT / "scripts" / "demo", ROOT / "index.html"
OPEN = '<script type="text/html" id="appSource">\n'
NARROW = "@media (max-width: 600px) { .ag-board { grid-template-columns: minmax(0, 1fr); } }"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def script(text: str) -> str:
    return f"<script>\n{text}\n</script>"


def app_page() -> str:
    html = read(UI / "index.html")
    html = re.sub(r'<meta http-equiv="Content-Security-Policy"[^\n]*\n', "", html)
    logo = base64.b64encode((UI / "logo.svg").read_bytes()).decode()
    html = html.replace('href="logo.svg"', f'href="data:image/svg+xml;base64,{logo}"')
    html = html.replace('<script src="vendor/qtwebchannel/qwebchannel.js"></script>\n', "")
    html = re.sub(r'<link rel="stylesheet" href="([^"]+)">',
                  lambda m: f"<style>\n{read(UI / m[1])}\n</style>", html)
    html = re.sub(r'<script src="([^"]+)"></script>',
                  lambda m: script(read(DEMO / "mock.js" if m[1] == "js/mock.js" else UI / m[1])), html)
    return html.replace("</body>", f"<style>{NARROW}</style>\n{script(read(DEMO / 'site.js'))}\n</body>")


def main() -> None:
    page = read(PAGE)
    start = page.index(OPEN) + len(OPEN)
    end = page.index("\n</script>", start)  # the inner ones are written as <\/script
    demo = app_page().rstrip("\n")
    assert "<!--" not in demo, "a comment opener would swallow the rest of the page"
    demo = demo.replace("</script", "<\\/script")
    PAGE.write_text(page[:start] + demo + page[end:], encoding="utf-8", newline="\r\n")


if __name__ == "__main__":
    main()
