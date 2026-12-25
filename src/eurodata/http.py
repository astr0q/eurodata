"""The shared HTTP client: a time limit, retries, progress messages and a disk cache."""

import hashlib
import json
import logging
import os
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

from eurodata.errors import SourceUnavailableError

log = logging.getLogger("eurodata")

# Settings. Change them as eurodata.http.TIMEOUT = 180, and so on.
TIMEOUT = 60.0  # seconds for one request, retries included
CACHE_TTL = 24 * 3600.0  # seconds a saved reply stays fresh; 0 turns the cache off
CACHE_DIR = Path(os.environ.get("EURODATA_CACHE_DIR") or Path.home() / ".cache" / "eurodata")

_ATTEMPTS = 3
_SLOW_AFTER = 10.0
_client = httpx.Client(follow_redirects=True)


def clear_cache() -> None:
    """Delete every saved reply."""
    for path in CACHE_DIR.glob("*.cache"):
        path.unlink(missing_ok=True)


def get_json(url: str, params: Any = None) -> Any:
    return _get(url, params, json.loads)


def get_text(url: str, params: Any = None) -> str:
    """The reply body, or "" if the source answers 404 (the ECB's "no such series")."""
    return _get(url, params, str, missing_ok=True)


def _get(url: str, params: Any, parse: Callable[[str], Any], *, missing_ok: bool = False) -> Any:
    address = str(_client.build_request("GET", url, params=params).url)
    path = CACHE_DIR / f"{hashlib.sha256(address.encode()).hexdigest()}.cache"
    try:
        if CACHE_TTL and time.time() - path.stat().st_mtime < CACHE_TTL:
            return parse(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass  # not cached, or unreadable: download it

    text = _download(address, missing_ok)
    try:
        result = parse(text)
    except ValueError as exc:
        raise SourceUnavailableError(
            f"Unreadable reply, perhaps a maintenance page. Try later. Address: {address}"
        ) from exc
    if CACHE_TTL and text:
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            part = path.with_suffix(f".{os.getpid()}-{threading.get_ident()}.part")
            part.write_text(text, encoding="utf-8")
            part.replace(path)
        except OSError as exc:  # a full or read-only disk must not lose the data
            log.warning("Could not save to the cache: %s", exc)
    return result


def _download(address: str, missing_ok: bool) -> str:
    """GET `address`, retrying temporary failures, never running much past TIMEOUT."""
    host = httpx.URL(address).host
    started = time.monotonic()
    deadline = started + TIMEOUT
    notice = threading.Timer(
        _SLOW_AFTER, log.warning, ("Still waiting for %s (limit %.0f s)...", host, TIMEOUT)
    )
    notice.daemon = True
    notice.start()
    try:
        for attempt in range(1, _ATTEMPTS + 1):
            left = max(deadline - time.monotonic(), 0.001)
            try:
                limits = httpx.Timeout(left, connect=min(left, 10))
                with _client.stream("GET", address, timeout=limits) as response:
                    status = response.status_code
                    if status == 404 and missing_ok:
                        return ""
                    if status == 429 or status >= 500:
                        problem = f"HTTP {status}"
                    elif not response.is_success:
                        raise SourceUnavailableError(
                            f"{host} rejected the request (HTTP {status}). The dataset may have "
                            f"moved: please report it. Address: {address}"
                        )
                    else:
                        body = bytearray()
                        for chunk in response.iter_bytes():
                            if time.monotonic() > deadline:
                                raise httpx.ReadTimeout("reply too slow")
                            body += chunk
                        return body.decode(response.encoding or "utf-8", errors="replace")
            except httpx.TimeoutException:
                problem = "no reply in time"
            except httpx.RequestError as exc:  # includes bad encodings, redirect loops
                problem = str(exc) or type(exc).__name__
            wait = 2 ** (attempt - 1)
            if attempt == _ATTEMPTS or time.monotonic() + wait >= deadline:
                break
            log.warning("%s: %s. Trying again in %d s.", host, problem, wait)
            time.sleep(wait)
    finally:
        notice.cancel()
    raise SourceUnavailableError(
        f"{host} failed: {problem} ({attempt} attempt(s), {time.monotonic() - started:.0f} s). "
        "Check your connection or try again in a few minutes. To wait longer, set "
        f"eurodata.http.TIMEOUT = 180. Address: {address}"
    )
