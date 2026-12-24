"""HTTP for the engines. One honest User-Agent; a site that refuses it is skipped, not worked around."""
from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, Optional
from urllib.parse import urlparse

HEADERS = {
    "User-Agent": "GlobalTradeDashboard-USExecutive/1.0 (+research; official sources only)",
    "Accept": "text/html,application/xhtml+xml,application/xml,application/json,application/pdf;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
MAX_BYTES = 30_000_000
HOST_GAP = 0.4  # seconds between requests to one host
HOST_OPEN = 3  # transfers one host serves at a time; ESMIS answers 502 when a dozen files are asked for at once

_locks: Dict[str, threading.Lock] = {}
HOST_STRIKES = 6  # failures in a row after which a host is left alone until the next run

_strikes: Dict[str, int] = {}
_open: Dict[str, threading.Semaphore] = {}
_last: Dict[str, float] = {}
_guard = threading.Lock()


class HostBusy(OSError):
    """The host failed several times in a row; nothing was sent."""


def get(url: str, *, timeout: float = 40, retries: int = 2, data: Optional[bytes] = None,
        headers: Optional[Dict[str, str]] = None) -> bytes:
    host = urlparse(url).netloc
    with _guard:
        lock = _locks.setdefault(host, threading.Lock())
        slots = _open.setdefault(host, threading.Semaphore(HOST_OPEN))
    for attempt in range(retries + 1):
        if _strikes.get(host, 0) >= HOST_STRIKES:
            raise HostBusy(f"skipped, {host} is not answering")
        with lock:
            wait = _last.get(host, 0) + HOST_GAP - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            _last[host] = time.monotonic()
        try:
            req = urllib.request.Request(url, data=data, headers={**HEADERS, **(headers or {})})
            with slots, urllib.request.urlopen(req, timeout=timeout) as resp:
                # The socket timeout only bounds one read; a server that drips
                # bytes needs a limit on the whole transfer.
                deadline, chunks, size = time.monotonic() + timeout * 2, [], 0
                while chunk := resp.read1(1 << 18):
                    chunks.append(chunk)
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise ValueError("response over 30 MB")
                    if time.monotonic() > deadline:
                        raise ValueError("transfer too slow")
                body = b"".join(chunks)
                if resp.status != 200:  # 202 is a bot-challenge page, not a document
                    raise ValueError(f"HTTP {resp.status}")
                _strikes[host] = 0
                return body
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504):
                _strikes[host] = 0  # it answers, just not with this
                raise
            _strikes[host] = _strikes.get(host, 0) + 1
            if attempt == retries:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            _strikes[host] = _strikes.get(host, 0) + 1
            if attempt == retries:
                raise
        time.sleep(3 * (attempt + 1))
    raise RuntimeError("unreachable")


def get_json(url: str, **kw: Any) -> Any:
    return json.loads(get(url, **kw).decode("utf-8"))


def query(base: str, params) -> str:
    return base + "?" + urllib.parse.urlencode(params)
