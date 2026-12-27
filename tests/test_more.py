import json
import math
from pathlib import Path
from typing import get_args

import openpyxl
import pandas as pd
import pytest

import eurodata
from eurodata import catalog, http
from eurodata.api import Indicator
from eurodata.countries import to_codes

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


def test_country_groups():
    assert to_codes(" baltic  STATES ") == ("EE", "LV", "LT")
    assert len(set(to_codes("EU members"))) == 27
    assert len(set(to_codes("euro area members"))) == 21
    assert to_codes("EU") == ("EU",)
    assert to_codes("euro area") == ("EA",)
    with pytest.raises(eurodata.errors.UnknownCountryError, match="Baltics"):
        to_codes("Baltcs")


def test_group_and_country_together_without_duplicates(reply):
    calls = reply("eurostat_gdp.json")
    eurodata.get("gdp", country=["LV", "Baltics", "PL"])
    assert [v for k, v in calls[0] if k == "geo"] == ["LV", "EE", "LT", "PL"]


def test_last_skips_unpublished_months(reply):
    reply("eurostat_unemployment.json")
    df = eurodata.get("unemployment", country=["LV", "EA"], last=1)
    assert list(df["country"]) == ["EA", "LV"]
    assert [str(d.date()) for d in df["date"]] == ["2026-10-01", "2026-10-01"]
    assert df["value"].notna().all()


@pytest.mark.parametrize("last", [0, -1, True, "3", 1.5])
def test_bad_last(last):
    with pytest.raises(ValueError, match="whole number"):
        eurodata.get("gdp", "LV", last=last)
    with pytest.raises(ValueError, match="whole number"):
        eurodata.get_series("ecb", "EXR.D.USD.EUR.SP00.A", last=last)


@pytest.mark.parametrize(("name", "read"), [("w.csv", pd.read_csv), ("w.xlsx", pd.read_excel)])
def test_wide(reply, tmp_path, name, read):
    reply("eurostat_debt.json")
    df = eurodata.get("debt", country=["LV", "EA"], wide=True, save=tmp_path / name)
    assert list(df.columns) == ["EA", "LV"]
    assert df.index.name == "date"
    assert df["LV"].tolist() == [46.2, 48.0]
    assert df.attrs["unit"] == "% of GDP"
    assert df.attrs["source"] == "eurostat"
    saved = read(tmp_path / name)
    assert list(saved.columns) == ["date", "EA", "LV"]
    assert list(pd.to_datetime(saved["date"])) == list(df.index)
    assert saved["LV"].tolist() == df["LV"].tolist()


def test_type_and_help_list_the_catalog():
    names = list(catalog.load())
    assert list(get_args(Indicator)) == names
    listed = eurodata.__doc__.split("Indicators:")[1].split("Settings:")[0]
    assert [name.strip() for name in listed.replace("\n", " ").split(",")] == [
        " ".join(name.split()) for name in names
    ]


@pytest.mark.parametrize("wide", [True, False])
def test_excel_file_is_readable_as_opened(reply, tmp_path, wide):
    reply("eurostat_debt.json")
    eurodata.get("debt", country=["LV", "EA"], wide=wide, save=tmp_path / "d.xlsx")
    book = openpyxl.load_workbook(tmp_path / "d.xlsx")
    assert book.sheetnames == ["Data", "About"]
    data = book["Data"]
    assert data["A2"].number_format == "YYYY-MM-DD"
    assert data.column_dimensions["A"].width >= 12  # narrower shows ####
    assert data.freeze_panes == "B2"
    about = dict(book["About"].iter_rows(values_only=True))
    assert (about["unit"], about["source"]) == ("% of GDP", "eurostat")


def test_locked_file_says_to_close_excel(reply, tmp_path, monkeypatch):
    reply("eurostat_debt.json")

    def locked(*args, **kwargs):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(pd, "ExcelWriter", locked)
    with pytest.raises(PermissionError, match="close it"):
        eurodata.get("debt", country=["LV", "EA"], save=tmp_path / "d.xlsx")
