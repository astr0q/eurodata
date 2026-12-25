import pandas as pd
import pytest

pytest.importorskip("mcp")

from eurodata import mcp_server  # noqa: E402


def test_long_results_keep_the_latest_rows(monkeypatch):
    dates = pd.date_range("2020-01-01", periods=600)
    table = pd.DataFrame({"date": dates, "country": "EA", "value": range(600)})
    monkeypatch.setattr(mcp_server.eurodata, "get", lambda *a, **k: table)
    lines = mcp_server.get_data("policy rate").splitlines()
    assert lines[0].startswith("# Only the latest 500 of 600")
    assert len(lines) == 502
    assert lines[2].endswith(",100") and lines[-1].endswith(",599")


def test_search_tool():
    assert "unemployment" in mcp_server.search_indicators("jobless")


def test_errors_keep_their_message():
    with pytest.raises(mcp_server.ToolError, match="needs a country"):
        mcp_server.get_data("gdp")
