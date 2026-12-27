import io
import json
from pathlib import Path

import pandas as pd
import pytest

import eurodata
from eurodata import catalog, cli, http

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def reply(monkeypatch):
    calls = []

    def serve(name):
        data = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
        monkeypatch.setattr(http, "get_json", lambda url, params: calls.append(params) or data)
        return calls

    return serve


def test_annual_budget_balance(reply):
    calls = reply("eurostat_balance.json")
    df = eurodata.get("deficit", country=["LV", "euro area"], start="2024-06", end="2025")
    assert ("sinceTimePeriod", "2024") in calls[0]
    assert ("untilTimePeriod", "2025") in calls[0]
    assert ("geo", "EA21") in calls[0]
    assert set(df["frequency"]) == {"A"}
    lv = df[df["country"] == "LV"]
    assert [str(d.date()) for d in lv["date"]] == ["2024-01-01", "2025-01-01"]
    assert list(lv["value"]) == [-1.8, -2.5]


def test_get_prints_a_readable_table(reply, capsys):
    reply("eurostat_debt.json")
    assert cli.main(["get", "government debt", "LV", "euro area"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("government debt, % of GDP (source: eurostat)")
    assert "48.0" in out


def test_csv_output_reads_back_and_save_writes(reply, capsys, tmp_path):
    reply("eurostat_debt.json")
    path = tmp_path / "debt.csv"
    assert cli.main(["get", "debt", "LV", "EA", "--csv", "--save", str(path)]) == 0
    printed = pd.read_csv(io.StringIO(capsys.readouterr().out))
    assert printed.equals(pd.read_csv(path))
    assert len(printed) == 4


def test_errors_are_one_line_and_exit_1(capsys):
    assert cli.main(["get", "inflaton", "LV"]) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("error: Unknown indicator")
    assert not captured.out


def test_search(capsys):
    assert cli.main(["search", "wage"]) == 0
    assert "wage growth" in capsys.readouterr().out


def test_last_and_wide(reply, capsys):
    reply("eurostat_debt.json")
    assert cli.main(["get", "debt", "LV", "EA", "--last", "1", "--wide"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "government debt, % of GDP (source: eurostat)"
    assert lines[1].split() == ["date", "EA", "LV"]
    assert lines[2].split() == ["2026-04-01", "88.8", "48.0"]
    assert len(lines) == 3
    assert cli.main(["get", "debt", "LV", "EA", "--wide", "--csv"]) == 0
    assert capsys.readouterr().out.splitlines()[0] == "date,EA,LV"


def test_plain_command_is_a_guide(capsys):
    assert cli.main([]) == 0
    out = capsys.readouterr().out
    assert all(f"  {name} " in out for name in catalog.load())
    assert "Examples:" in out


def test_version(capsys):
    with pytest.raises(SystemExit) as stop:
        cli.main(["--version"])
    assert stop.value.code == 0
    assert capsys.readouterr().out.strip() == f"eurodata {eurodata.__version__}"


def test_says_where_it_saved(reply, capsys, tmp_path):
    reply("eurostat_debt.json")
    path = str(tmp_path / "debt.xlsx")
    assert cli.main(["get", "debt", "LV", "EA", "--save", path]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == f"Saved 4 rows to {path}"
