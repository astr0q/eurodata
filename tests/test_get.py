import json
import math
from pathlib import Path

import pytest

import eurodata
from eurodata import errors, http

FIXTURES = Path(__file__).parent / "fixtures"


def load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.fixture
def reply(monkeypatch):
    """Serve a saved response and record what was asked for."""
    calls = []

    def serve(data):
        monkeypatch.setattr(
            http, "get_json", lambda url, params: calls.append((url, params)) or data
        )
        return calls

    return serve


def test_inflation_end_to_end(reply):
    calls = reply(load("eurostat_hicp.json"))
    df = eurodata.get("HICP", country=["Latvia", "de", "PL"], start="2026-09", end="2026")

    url, params = calls[0]
    assert url.endswith("/prc_hicp_minr")
    assert params == [
        ("coicop18", "TOTAL"),
        ("unit", "RCH_A"),
        ("geo", "LV"),
        ("geo", "DE"),
        ("geo", "PL"),
        ("sinceTimePeriod", "2026-09"),
        ("untilTimePeriod", "2026-12"),
    ]
    assert list(df["country"]) == ["DE"] * 3 + ["LV"] * 3 + ["PL"] * 3
    latest_lv = df[df["country"] == "LV"].iloc[-1]
    assert (str(latest_lv["date"].date()), latest_lv["value"]) == ("2026-11-01", 3.5)
    assert latest_lv["series_id"] == "prc_hicp_minr/M.RCH_A.TOTAL.LV"
    assert latest_lv["indicator"] == "inflation"


def test_gaps_stay_nan_and_codes_are_translated(reply):
    data = load("eurostat_gaps.json")
    data["status"] = {"2": "p"}  # no recent observation carried a flag, so add one
    calls = reply(data)
    df = eurodata.get("inflation", country=["Greece", "UK"])

    assert ("geo", "EL") in calls[0][1] and ("geo", "UK") in calls[0][1]
    assert set(df["country"]) == {"GR", "GB"}
    assert all(math.isnan(v) for v in df[df["country"] == "GB"]["value"])
    assert df[df["country"] == "GR"]["flag"].iloc[-1] == "p"


def test_all_missing_is_no_data(reply):
    data = load("eurostat_gaps.json")
    data["value"] = {}
    reply(data)
    with pytest.raises(errors.NoDataError):
        eurodata.get("inflation", country=["GR", "UK"])


@pytest.mark.parametrize(
    ("kwargs", "error", "message"),
    [
        ({"indicator": "inflaton", "country": "LV"}, errors.UnknownIndicatorError, "inflation"),
        ({"indicator": "inflation", "country": "Latvai"}, errors.UnknownCountryError, "Latvia"),
        ({"indicator": "inflation"}, ValueError, "needs a country"),
        ({"indicator": "inflation", "country": []}, ValueError, "empty"),
        ({"indicator": "inflation", "country": "LV", "start": "15"}, ValueError, "Bad date"),
        ({"indicator": "inflation", "country": "LV", "source": "x"}, ValueError, "eurostat"),
        (
            {"indicator": "inflation", "country": "LV", "start": "2026", "end": "2025"},
            ValueError,
            "after",
        ),
    ],
)
def test_bad_requests(kwargs, error, message):
    with pytest.raises(error, match=message):
        eurodata.get(**kwargs)
