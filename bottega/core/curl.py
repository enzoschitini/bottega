"""Import and export of requests as ``curl`` commands. Nothing here runs a process or reads a file.

An import either reproduces what curl would send or fails: nothing that changes the request is
silently left out."""

import base64
import re
from urllib.parse import quote_plus

METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS")

# One piece of a word, as a POSIX shell reads it. Adjacent pieces form a single word.
# Line continuations (bash, CMD, PowerShell) only exist here, that is, outside quotes.
_PIECE = re.compile(
    r"""(?P<space>\s+)
      | (?P<join>\\\r?\n|(?<=\s)[\^`]\r?\n)
      | \$'(?P<ansi>(?:\\.|[^'\\])*)'
      | '(?P<single>[^']*)'
      | "(?P<double>(?:\\.|[^"\\])*)"
      | \\(?P<escaped>.)
      | (?P<bare>[$^`]|[^\s'"\\$^`]+)""",
    re.VERBOSE | re.DOTALL,
)
_ANSI = {"n": "\n", "r": "\r", "t": "\t", "\\": "\\", "'": "'", '"': '"'}
_URL_START = re.compile(r"https?://|localhost|127\.0\.0\.1|\{\{")

# Options that do not change what is sent.
_FLAGS = {"-s", "-S", "-k", "-L", "-v", "-i", "-f", "-N", "-g", "-4", "-6", "-#", "-O",
          "--silent", "--show-error", "--insecure", "--location", "--location-trusted", "--verbose", "--include",
          "--fail", "--fail-with-body", "--no-buffer", "--globoff", "--compressed", "--progress-bar",
          "--no-progress-meter", "--http1.1", "--http2", "--ipv4", "--ipv6", "--remote-name", "--no-keepalive"}
_IGNORED = {"-o", "-w", "-m", "-x", "-D", "-c", "-E", "--output", "--write-out", "--max-time", "--connect-timeout",
            "--retry", "--retry-delay", "--retry-max-time", "--proxy", "--dump-header", "--cookie-jar", "--cert",
            "--key", "--cacert", "--max-redirs", "--stderr"}
# Short name of each option that is imported and takes a value; the other names map to it.
_VALUED = {"-X": "-X", "--request": "-X", "-H": "-H", "--header": "-H", "-d": "-d", "--data": "-d",
           "--data-ascii": "-d", "--data-raw": "-d", "--data-binary": "-d", "--data-urlencode": "--data-urlencode",
           "--json": "--json", "--url": "--url", "-u": "-u", "--user": "-u", "-A": "-A", "--user-agent": "-A",
           "-e": "-e", "--referer": "-e", "-b": "-b", "--cookie": "-b"}
_SWITCHES = {"-G": "-G", "--get": "-G", "-I": "-I", "--head": "-I"}


def _pieces(text: str):
    """``(kind, value, position)`` of each piece; ``ValueError`` on an unterminated quote."""
    position = 0
    while position < len(text):
        match = _PIECE.match(text, position)
        if not match:
            raise ValueError("unterminated quote")
        yield match.lastgroup, match[match.lastgroup], position
        position = match.end()


def _is_cmd(text: str) -> bool:
    """CMD quoting ("Copy as cURL" on Windows): the first argument or the URL starts with ``^"``."""
    words, new_word = 0, True
    try:
        for kind, _, position in _pieces(text):
            if kind == "space":
                new_word = True
                continue
            if kind == "join":
                continue
            if new_word:
                words += 1
                if words > 1 and text.startswith('^"', position) and (words == 2 or _URL_START.match(text, position + 2)):
                    return True
            new_word = False
    except ValueError:
        pass
    return False


def _words(text: str) -> list[str]:
    if _is_cmd(text):  # ^ escapes anything; ^ before a line break removes that break
        text = re.sub(r"\^(\r\n|\n|.)", lambda m: "" if m[1] in ("\r\n", "\n") else m[1], text, flags=re.DOTALL)
    words, word = [], None
    for kind, value, _ in _pieces(text):
        if kind == "join":
            continue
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


def _options(words: list[str]):
    """``(option, value)`` pairs; a positional word comes as ``(None, word)``."""
    rest = iter(words)

    def take(option, attached=""):
        value = attached or next(rest, None)
        if value is None:
            raise ValueError(f"missing value for {option}")
        return value

    for word in rest:
        if not word.startswith("-") or word == "-":
            yield None, word
            continue
        # "-sXPOST" is -s followed by -X POST
        names = [word] if word.startswith("--") else ["-" + letter for letter in word[1:]]
        for index, name in enumerate(names):
            if name in _FLAGS:
                continue
            if name in _SWITCHES:
                yield _SWITCHES[name], ""
                continue
            attached = "" if word.startswith("--") else word[index + 2:]
            if name in _IGNORED:
                take(name, attached)
            elif name in _VALUED:
                yield _VALUED[name], take(name, attached)
            else:
                raise ValueError(f"unsupported curl option: {name}")
            break


def _urlencode(value: str) -> str:
    """``--data-urlencode``: "content", "=content" or "name=content"."""
    name, equals, content = value.partition("=")
    if not equals:
        if "@" in value:
            raise ValueError("data read from a file cannot be imported")
        name, content = "", value
    elif "@" in name:
        raise ValueError("data read from a file cannot be imported")
    return (name + "=" if name else "") + quote_plus(content, safe="")


def from_curl(text: str) -> dict:
    """``{method, url, headers, body}``; ``ValueError`` if ``text`` is not a curl command
    or cannot be reproduced."""
    words = _words(text.strip())
    if len(words) < 2 or words[0].lower() not in ("curl", "curl.exe"):
        raise ValueError("not a curl command")
    method, urls, headers, body, switches, has_data, is_json = "", [], [], "", set(), False, False
    for option, value in _options(words[1:]):
        if option in (None, "--url"):
            urls.append(value)
        elif option in ("-G", "-I"):
            switches.add(option)
        elif option == "-X":
            method = value.upper()
            if method not in METHODS:
                raise ValueError(f"unsupported method: {value}")
        elif option == "-H":
            headers.append(value)
        elif option in ("-d", "--data-urlencode", "--json"):
            if option == "--data-urlencode":
                value = _urlencode(value)
            body += ("&" if has_data and option != "--json" else "") + value
            has_data, is_json = True, is_json or option == "--json"
        elif option == "-u":
            if ":" not in value:
                raise ValueError("-u without a password")
            headers.append("Authorization: Basic " + base64.b64encode(value.encode()).decode())
        elif option == "-A":
            headers.append("User-Agent: " + value)
        elif option == "-e":
            headers.append("Referer: " + value)
        elif option == "-b":
            if "=" not in value:
                raise ValueError("cookies read from a file cannot be imported")
            headers.append("Cookie: " + value)
    if len(urls) != 1 or not urls[0]:
        raise ValueError("a curl command with exactly one URL is needed")
    url = urls[0]
    if is_json:
        present = {header.split(":")[0].strip().lower() for header in headers}
        headers += [f"{name}: application/json" for name in ("Content-Type", "Accept") if name.lower() not in present]
    if "-G" in switches:  # the data goes to the query string
        if has_data:
            url, hash_, fragment = url.partition("#")
            url += ("&" if "?" in url else "?") + body + hash_ + fragment
        body, has_data = "", False
        method = method or ("HEAD" if "-I" in switches else "GET")
    elif "-I" in switches:
        if has_data:
            raise ValueError("-I cannot be combined with data")
        method = method or "HEAD"
    return {"method": method or ("POST" if has_data else "GET"), "url": url,
            "headers": "\n".join(headers), "body": body}


def _quote(text: str) -> str:
    return "'" + text.replace("'", "'\\''") + "'"


def to_curl(request: dict, base: str) -> str:
    """The request as a curl command in POSIX (bash) quoting."""
    method, url = request["method"], _quote(request["url"].replace("{{base}}", base))
    if method not in METHODS:  # it goes unquoted into a command line
        raise ValueError(f"unsupported method: {method}")
    head = method == "HEAD" and not request["body"]  # "-X HEAD" would wait for a body
    parts = [f"curl -I {url}" if head else f"curl -X {method} {url}"]
    parts += [f"-H {_quote(line.strip())}" for line in request["headers"].splitlines() if line.strip()]
    if request["body"]:
        parts.append(f"--data-raw {_quote(request['body'])}")  # -d would treat a leading @ as a file
    return " \\\n  ".join(parts)
