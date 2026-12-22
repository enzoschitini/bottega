"""Sends the saved requests and waits for local servers. Blocking: call from a worker thread."""

import codecs
import re
import socket
import threading
import time

import httpx

MAX_BODY = 2 * 1024 * 1024
LOCAL_HOSTS = ("localhost", "127.0.0.1")
_BARE_LOCAL = re.compile(r"(localhost|127\.0\.0\.1)(:\d+)?([/?#]|$)", re.IGNORECASE)


def send(request: dict, base: str, timeout: float = 30.0) -> dict:
    """``{status, reason, ms, size, headers, body, truncated}`` or ``{error, port}``.

    ``port`` is set only when a local server refused the connection.
    """
    url = None
    try:
        url = _url(request["url"].replace("{{base}}", base).strip())
        return _send(request, url, timeout)
    except Exception as error:  # whatever was typed, the answer goes to the screen
        port = None
        if url is not None and url.host in LOCAL_HOSTS and _refused(error):
            port = url.port or (443 if url.scheme == "https" else 80)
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


def _send(request: dict, url: httpx.URL, timeout: float) -> dict:
    start = time.monotonic()
    body, truncated = bytearray(), False
    # A local server is never reached through the system proxy.
    with httpx.Client(timeout=timeout, follow_redirects=True, trust_env=url.host not in LOCAL_HOSTS) as client:
        with client.stream(request["method"], url, headers=_headers(request["headers"]),
                           content=request["body"].encode() or None) as response:
            for chunk in response.iter_bytes():
                body += chunk
                if len(body) > MAX_BODY:
                    truncated = True
                    del body[MAX_BODY:]
                    break
                if time.monotonic() - start > timeout:  # httpx only limits each read
                    raise TimeoutError("timed out")
    size = len(body)
    length = response.headers.get("content-length", "")
    if truncated and length.isdigit() and "content-encoding" not in response.headers:
        size = int(length)
    return {
        "status": response.status_code,
        "reason": response.reason_phrase,
        "ms": round((time.monotonic() - start) * 1000),
        "size": size,
        "headers": "\n".join(f"{name}: {value}" for name, value in response.headers.multi_items()),
        "body": body.decode(_charset(response), errors="replace"),
        "truncated": truncated,
    }


def _charset(response: httpx.Response) -> str:
    try:
        return codecs.lookup(response.charset_encoding or "utf-8").name
    except LookupError:
        return "utf-8"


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
