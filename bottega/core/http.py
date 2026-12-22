"""Sends the saved requests and waits for local servers. Blocking: call from a worker thread."""

import codecs
import ipaddress
import re
import socket
import threading
import time

import httpx

MAX_BODY = 2 * 1024 * 1024
MAX_REDIRECTS = 10
LOCAL_HOSTS = ("localhost", "127.0.0.1")  # a refused port is offered to be started only for these
_BARE_LOCAL = re.compile(r"(localhost|127\.0\.0\.1)(:\d+)?([/?#]|$)", re.IGNORECASE)


def send(request: dict, base: str, timeout: float = 30.0, cancelled: threading.Event | None = None) -> dict:
    """``{status, reason, ms, size, headers, body, binary, truncated}`` or ``{error, port}``.

    ``port`` is set only when a local server refused the connection. Setting ``cancelled`` stops
    before the next redirect or piece of the body.
    """
    try:
        url = _url(request["url"].replace("{{base}}", base).strip())
        return _send(request, url, timeout, cancelled or threading.Event())
    except Exception as error:  # whatever was typed, the answer goes to the screen
        port = None
        try:
            target = error.request.url  # not the typed one after a redirect
        except (AttributeError, RuntimeError):
            target = None
        if target is not None and target.host in LOCAL_HOSTS and _refused(error):
            port = _port(target)
        return {"error": str(error) or type(error).__name__, "port": port}


def _url(text: str) -> httpx.URL:
    if _BARE_LOCAL.match(text):  # curl accepts "localhost:8000/x"
        text = "http://" + text
    url = httpx.URL(text)
    if url.scheme not in ("http", "https") or not url.host:
        raise ValueError(f"invalid URL: {text!r} (it must start with http:// or https://)")
    return url


def _headers(text: str) -> list[tuple[bytes, bytes]]:
    pairs = (line.split(":", 1) for line in text.splitlines() if ":" in line)
    return [(name.strip().encode(), value.strip().encode()) for name, value in pairs]


def _port(url: httpx.URL) -> int:
    return url.port or (443 if url.scheme == "https" else 80)


def _is_local(host: str) -> bool:
    """A loopback or unspecified address: never reached through the system proxy."""
    host = host.lower().rstrip(".")
    if host == "localhost" or host.endswith(".localhost"):
        return True
    try:
        address = ipaddress.ip_address(host.split("%")[0])
    except ValueError:
        return False
    address = getattr(address, "ipv4_mapped", None) or address
    return address.is_loopback or address.is_unspecified


def _keeps_headers(before: httpx.URL, after: httpx.URL) -> bool:
    """Same origin, or the same host moving from http to https."""
    if before.host != after.host:
        return False
    if before.scheme == "http" and after.scheme == "https":
        return True
    return (before.scheme, _port(before)) == (after.scheme, _port(after))


def _send(request: dict, url: httpx.URL, timeout: float, cancelled: threading.Event) -> dict:
    """Redirects are followed here: httpx would take custom headers to any other site."""
    start = time.monotonic()
    method, headers = request["method"], _headers(request["headers"])
    content = request["body"].encode() or None
    cookies = httpx.Cookies()  # those the servers set along the way
    for _ in range(MAX_REDIRECTS + 1):
        _check(start, timeout, cancelled)
        with httpx.Client(timeout=timeout, cookies=cookies, trust_env=not _is_local(url.host)) as client:
            with client.stream(method, url, headers=headers, content=content) as response:
                status = response.status_code
                if status not in (301, 302, 303, 307, 308) or "location" not in response.headers:
                    return _result(response, start, timeout, cancelled)
                target = _url(str(url.join(response.headers["location"])))
                if (status == 303 and method != "HEAD") or (status in (301, 302) and method == "POST"):
                    method, content = "GET", None
                    headers = [(name, value) for name, value in headers
                               if name.lower() not in (b"content-type", b"content-length", b"transfer-encoding")]
                if _keeps_headers(url, target):
                    cookies = client.cookies
                elif content:  # the body does not go to another site: show the redirect itself
                    return _result(response, start, timeout, cancelled)
                else:
                    headers, cookies = [], httpx.Cookies()
                url = target
    raise ValueError(f"more than {MAX_REDIRECTS} redirects")


def _check(start: float, timeout: float, cancelled: threading.Event) -> None:
    if cancelled.is_set():
        raise InterruptedError("cancelled")
    if time.monotonic() - start > timeout:  # httpx only limits each read
        raise TimeoutError("timed out")


def _result(response: httpx.Response, start: float, timeout: float, cancelled: threading.Event) -> dict:
    body, truncated = bytearray(), False
    for chunk in response.iter_bytes():
        body += chunk
        if len(body) > MAX_BODY:
            truncated = True
            del body[MAX_BODY:]
            break
        _check(start, timeout, cancelled)
    size = len(body)
    length = response.headers.get("content-length", "")
    if truncated and length.isdigit() and "content-encoding" not in response.headers:
        size = int(length)
    data = bytes(body)
    binary = _is_binary(response, data, truncated)
    return {
        "status": response.status_code,
        "reason": response.reason_phrase,
        "ms": round((time.monotonic() - start) * 1000),
        "size": size,
        "headers": "\n".join(f"{name}: {value}" for name, value in response.headers.multi_items()),
        "body": "" if binary else _decode(data, response.charset_encoding or "utf-8", not truncated),
        "binary": binary,
        "truncated": truncated,
    }


def _is_binary(response: httpx.Response, data: bytes, truncated: bool) -> bool:
    mime = response.headers.get("content-type", "").split(";")[0].strip().lower()
    family = mime.split("/")[0]
    if mime in ("application/pdf", "application/zip", "application/gzip"):
        return True
    if family in ("image", "audio", "video", "font") and not mime.endswith("+xml"):
        return True
    charset = (response.charset_encoding or "").lower()
    if b"\0" in data[:8192] and not charset.startswith(("utf-16", "utf-32")):
        return True
    if charset or family == "text" or any(word in mime for word in ("json", "xml", "javascript", "urlencoded")):
        return False
    try:
        codecs.getincrementaldecoder("utf-8")().decode(data, not truncated)
    except UnicodeDecodeError:
        return True
    return False


def _decode(data: bytes, charset: str, complete: bool) -> str:
    try:
        text = codecs.getincrementaldecoder(charset)().decode(data, complete)
        if isinstance(text, str):  # not so for codecs such as base64
            return text
    except Exception:  # unknown charset, or not the one the server says
        pass
    return codecs.getincrementaldecoder("utf-8")("replace").decode(data, complete)


def _refused(error: BaseException) -> bool:
    while error is not None:
        if isinstance(error, ConnectionRefusedError) or "10061" in str(error):
            return True
        error = error.__cause__ or error.__context__
    return False


def wait_port(port: int, timeout: float = 30.0, cancelled: threading.Event | None = None) -> bool:
    """True as soon as something on this machine accepts connections on ``port``."""
    cancelled = cancelled or threading.Event()
    deadline = time.monotonic() + timeout
    while not cancelled.is_set():
        # "localhost" may be served on IPv4 or only on IPv6.
        for family, host in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return False
            try:
                with socket.socket(family) as probe:
                    probe.settimeout(min(remaining, 0.25))
                    probe.connect((host, port))
                return True
            except OSError:
                pass
        cancelled.wait(max(0, min(0.1, deadline - time.monotonic())))
    return False
