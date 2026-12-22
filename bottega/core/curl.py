"""Import and export of requests as ``curl`` commands. Nothing here runs a process or reads a file."""

import re

# One piece of a word, as a POSIX shell reads it. Adjacent pieces form a single word.
_PIECE = re.compile(
    r"""(?P<space>\s+)
      | \$'(?P<ansi>(?:\\.|[^'\\])*)'
      | '(?P<single>[^']*)'
      | "(?P<double>(?:\\.|[^"\\])*)"
      | \\(?P<escaped>.)
      | (?P<bare>\$|[^\s'"\\$]+)""",
    re.VERBOSE | re.DOTALL,
)
_ANSI = {"n": "\n", "r": "\r", "t": "\t", "\\": "\\", "'": "'", '"': '"'}

_METHOD = ("-X", "--request")
_HEADER = ("-H", "--header")
_DATA = ("-d", "--data", "--data-raw", "--data-binary")
_URL = ("--url",)
# Options that are not imported but consume the next word, which must not be taken for the URL.
_SKIPPED = ("-o", "--output", "-u", "--user", "-A", "--user-agent", "-e", "--referer", "-b", "--cookie",
            "-c", "--cookie-jar", "-F", "--form", "-m", "--max-time", "--connect-timeout", "-x", "--proxy",
            "-w", "--write-out", "--retry", "-E", "--cert", "--key", "--cacert")
_WITH_VALUE = _METHOD + _HEADER + _DATA + _URL + _SKIPPED


def _join_lines(text: str) -> str:
    """Remove the line continuations of bash, CMD and PowerShell."""
    if re.search(r'\s\^"', text):  # CMD quoting ("Copy as cURL" on Windows): ^ escapes anything
        return re.sub(r"\^(.)", r"\1", re.sub(r"\^\r?\n", " ", text), flags=re.DOTALL)
    return re.sub(r"(?<=\s)[\\^`]\r?\n", " ", text)


def _words(text: str) -> list[str]:
    words, word, position = [], None, 0
    while position < len(text):
        match = _PIECE.match(text, position)
        if not match:
            raise ValueError("unterminated quote")
        position = match.end()
        kind, value = match.lastgroup, match[match.lastgroup]
        if kind == "space":
            if word is not None:
                words.append(word)
            word = None
            continue
        if kind == "double":
            value = re.sub(r'\\([\\"$`])', r"\1", value)
        elif kind == "ansi":
            value = re.sub(r"\\(.)", lambda m: _ANSI.get(m[1], m[0]), value, flags=re.DOTALL)
        word = (word or "") + value
    if word is not None:
        words.append(word)
    return words


def from_curl(text: str) -> dict:
    """``{method, url, headers, body}``; ``ValueError`` if ``text`` is not a curl command."""
    words = _words(_join_lines(text.strip()))
    if len(words) < 2 or words[0].lower() not in ("curl", "curl.exe"):
        raise ValueError("not a curl command")
    method, url, headers, data, positional = "", "", [], [], []
    rest = iter(words[1:])
    for word in rest:
        option, value = word, None
        if word in _WITH_VALUE:
            value = next(rest, "")
        elif word[:2] in ("-X", "-H", "-d") and len(word) > 2:
            option, value = word[:2], word[2:]
        if option in _METHOD:
            method = value
        elif option in _HEADER:
            headers.append(value)
        elif option in _DATA:
            data.append(value)
        elif option in _URL:
            url = value
        elif value is None and not word.startswith("-"):
            positional.append(word)
    if not url:
        looks_like_url = re.compile(r"https?://|localhost|127\.0\.0\.1|\{\{")
        url = next((w for w in positional if looks_like_url.match(w)), positional[0] if positional else "")
    if not url:
        raise ValueError("curl command without a URL")
    body = "&".join(data)
    return {"method": (method or ("POST" if data else "GET")).upper(), "url": url,
            "headers": "\n".join(headers), "body": body}


def _quote(text: str) -> str:
    return "'" + text.replace("'", "'\\''") + "'"


def to_curl(request: dict, base: str) -> str:
    """The request as a curl command in POSIX (bash) quoting."""
    parts = [f"curl -X {request['method']} {_quote(request['url'].replace('{{base}}', base))}"]
    parts += [f"-H {_quote(line.strip())}" for line in request["headers"].splitlines() if line.strip()]
    if request["body"]:
        parts.append(f"--data-raw {_quote(request['body'])}")  # -d would treat a leading @ as a file
    return " \\\n  ".join(parts)
