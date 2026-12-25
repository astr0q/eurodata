import json
import math
from pathlib import Path

import pytest

import eurodata
from eurodata import errors, http
from eurodata.sources import latvia

FIXTURE = Path(__file__).parent / "fixtures" / "latvia_cpi.json"


@pytest.fixture
def reply(monkeypatch):
    def serve(change=lambda data: None):
        data = json.loads(FIXTURE.read_text(encoding="utf-8"))
        change(data)
        calls = []
        monkeypatch.setattr(
            http, "get_json", lambda url, params: calls.append((url, params)) or data
        )
        return calls

    return serve


def test_cpi_defaults_to_latvia(reply):
    calls = reply()
    df = eurodata.get("cpi", start="2026-09-15", end="2026-10")

    url, params = calls[0]
    assert url.endswith("/PCI021m/data")
    assert params["valueCodes[ContentsCode]"] == "PCI021m6"
    assert [str(d.date()) for d in df["date"]] == ["2026-09-01", "2026-10-01"]
    assert list(df["value"]) == [3.2, 3.1]
    assert set(df["series_id"]) == {"PCI021m/0.PCI021m6"}
    assert set(df["country"]) == {"LV"}


def test_missing_value_and_status(reply):
    def blank_last(data):
        data["value"][-1] = None
        data["status"] = {str(len(data["value"]) - 1): ".."}

    reply(blank_last)
    last = eurodata.get("cpi").iloc[-1]
    assert math.isnan(last["value"])
    assert last["flag"] == ".."


def test_dates_outside_the_series_are_no_data(reply):
    reply()
    with pytest.raises(errors.NoDataError):
        eurodata.get("cpi", start="2030")


def test_cpi_is_latvia_only(reply):
    reply()
    with pytest.raises(errors.CountryNotSupportedError):
        eurodata.get("cpi", country="DE")


def test_inflation_prefers_eurostat_unless_latvia_is_forced(reply):
    calls = reply()
    df = eurodata.get("inflation", country="LV", source="latvia")
    assert calls[0][0].endswith("/PCS011m/data")
    assert set(df["source"]) == {"latvia"}


def test_throttle_waits_after_30_calls(monkeypatch):
    waits = []
    monkeypatch.setattr(latvia, "_recent", type(latvia._recent)(maxlen=30))
    monkeypatch.setattr(latvia.time, "monotonic", lambda: 100.0)
    monkeypatch.setattr(latvia.time, "sleep", waits.append)
    for _ in range(31):
        latvia._throttle()
    assert waits == [10.0]
