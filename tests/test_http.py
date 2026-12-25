import httpx
import pytest

import eurodata
from eurodata import errors, http

URL = "https://example.org/data"


@pytest.fixture
def server(monkeypatch):
    """Answer requests from a list of statuses or exceptions; count what was asked."""
    seen = []

    def serve(*replies):
        remaining = list(replies)

        def handler(request):
            seen.append(str(request.url))
            reply = remaining.pop(0)
            if isinstance(reply, type):
                raise reply("boom", request=request)
            status, body = reply if isinstance(reply, tuple) else (reply, '{"ok": 1}')
            return httpx.Response(status, text=body)

        monkeypatch.setattr(http, "_client", httpx.Client(transport=httpx.MockTransport(handler)))
        monkeypatch.setattr(http.time, "sleep", lambda _: None)
        return seen

    return serve


def test_retries_temporary_failures_and_says_so(server, caplog):
    seen = server(503, 429, 200)
    assert http.get_json(URL) == {"ok": 1}
    assert len(seen) == 3
    assert "Trying again" in caplog.text


@pytest.mark.parametrize(
    ("replies", "message"),
    [
        ((500, 500, 500), r"HTTP 500 \(3 attempt"),
        ((404,), "rejected.*HTTP 404.*example.org/data"),
        ((httpx.ConnectError,) * 3, "boom"),
        (((200, "<html>maintenance</html>"),), "Unreadable"),
    ],
)
def test_failures_explain_themselves(server, replies, message):
    seen = server(*replies)
    with pytest.raises(errors.SourceUnavailableError, match=message):
        http.get_json(URL)
    assert len(seen) == len(replies)


def test_no_retry_once_the_time_limit_is_spent(server, monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(http.time, "monotonic", lambda: clock[0])

    class Hang(httpx.ReadTimeout):
        def __init__(self, *args, **kwargs):
            clock[0] += http.TIMEOUT
            super().__init__(*args, **kwargs)

    seen = server(Hang)
    with pytest.raises(errors.SourceUnavailableError, match=r"1 attempt\(s\), 60 s"):
        http.get_json(URL)
    assert len(seen) == 1


def test_cache_serves_repeats_until_cleared_or_off(server, monkeypatch):
    seen = server(200, 200, 200, 200)
    assert http.get_json(URL, {"a": 1}) == http.get_json(URL, {"a": 1})
    assert len(seen) == 1
    http.get_json(URL, {"a": 2})
    assert len(seen) == 2

    eurodata.clear_cache()
    http.get_json(URL, {"a": 1})
    assert len(seen) == 3

    monkeypatch.setattr(http, "CACHE_TTL", 0)
    http.get_json(URL, {"a": 1})
    assert len(seen) == 4


def test_missing_series_and_bad_replies_are_not_cached(server):
    seen = server(404, 404, (200, "oops"), 200)
    assert http.get_text(URL) == http.get_text(URL) == ""
    with pytest.raises(errors.SourceUnavailableError):
        http.get_json(URL, {"b": 1})
    assert http.get_json(URL, {"b": 1}) == {"ok": 1}
    assert len(seen) == 4
