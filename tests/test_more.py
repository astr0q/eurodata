import json
import math
from pathlib import Path

import pandas as pd
import pytest

import eurodata
from eurodata import http

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def reply(monkeypatch):
    calls = []

    def serve(name):
        data = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
        monkeypatch.setattr(http, "get_json", lambda url, params: calls.append(params) or data)
        return calls

    return serve


def test_quarterly_gdp(reply):
    calls = reply("eurostat_gdp.json")
    df = eurodata.get("economic growth", country="LV", start="2025-11", end="2026-06-30")
    assert ("sinceTimePeriod", "2025-Q4") in calls[0]
    assert ("untilTimePeriod", "2026-Q2") in calls[0]
    assert [str(d.date()) for d in df["date"]] == ["2025-10-01", "2026-01-01", "2026-04-01"]
    assert list(df["value"]) == [2.8, 2.8, 3.2]
    assert set(df["frequency"]) == {"Q"}


def test_unemployment_euro_area_and_unpublished_month(reply):
    calls = reply("eurostat_unemployment.json")
    df = eurodata.get("jobless rate", country=["euro area", "LV"])
    assert ("geo", "EA21") in calls[0]
    assert set(df["country"]) == {"EA", "LV"}
    assert math.isnan(df[df["country"] == "LV"]["value"].iloc[-1])


def test_warns_about_a_country_without_data(reply, caplog):
    reply("eurostat_gdp.json")
    eurodata.get("gdp", country=["LV", "Japan"])
    assert "No gdp data for: JP" in caplog.text


@pytest.mark.parametrize(("name", "read"), [("gdp.csv", pd.read_csv), ("GDP.XLSX", pd.read_excel)])
def test_save(reply, tmp_path, name, read):
    reply("eurostat_gdp.json")
    df = eurodata.get("gdp", country="LV", save=tmp_path / name)
    saved = read(tmp_path / name)
    assert list(saved.columns) == list(df.columns)
    assert list(saved["value"]) == list(df["value"])
    assert list(pd.to_datetime(saved["date"])) == list(df["date"])


def test_bad_extension_fails_before_fetching(monkeypatch):
    monkeypatch.setattr(http, "get_json", lambda *a: pytest.fail("fetched"))
    with pytest.raises(ValueError, match="csv or .xlsx"):
        eurodata.get("gdp", country="LV", save="gdp.json")


@pytest.mark.parametrize(
    ("text", "found"),
    [("Jobless", ["unemployment"]), ("unemploymnt", ["unemployment"]), ("zzzz", [])],
)
def test_search(text, found):
    assert list(eurodata.search(text)["indicator"]) == found


def test_search_empty_lists_everything():
    assert len(eurodata.search("")) == 10


@pytest.mark.parametrize(
    "call",
    [
        lambda: eurodata.get(None, "LV"),
        lambda: eurodata.get("gdp", ["LV", None]),
        lambda: eurodata.get("fx", currency=5),
        lambda: eurodata.get_series("ecb", None),
        lambda: eurodata.search(None),
    ],
)
def test_wrong_types_say_what_is_expected(call):
    with pytest.raises(TypeError, match="must be text"):
        call()


def test_impossible_date():
    with pytest.raises(ValueError, match="no such date"):
        eurodata.get("gdp", "LV", start="2024-02-30")
