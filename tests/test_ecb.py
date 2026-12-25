import math
from pathlib import Path

import pytest

import eurodata
from eurodata import errors, http

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def reply(monkeypatch):
    calls = []

    def serve(name):
        text = (FIXTURES / name).read_text(encoding="utf-8") if name else ""
        monkeypatch.setattr(
            http, "get_text", lambda url, params: calls.append((url, params)) or text
        )
        return calls

    return serve


def test_policy_rate_needs_no_country(reply):
    calls = reply("ecb_policy_rate.csv")
    df = eurodata.get("ECB rate", start="2026-12-22", end="2026-12-24")

    url, params = calls[0]
    assert url.endswith("/FM/D.U2.EUR.4F.KR.DFR.LEV")
    assert params == {"format": "csvdata", "startPeriod": "2026-12-22", "endPeriod": "2026-12-24"}
    assert list(df["value"]) == [2.5, 2.75, 2.75]
    assert set(df["country"]) == {"EA"}
    assert set(df["unit"]) == {"% per annum"}
    assert df["flag"].isna().all()


def test_exchange_rate_keeps_holidays_as_nan(reply):
    calls = reply("ecb_usd_holiday.csv")
    df = eurodata.get("exchange rate", currency="usd")

    assert calls[0][0].endswith("/EXR/D.USD.EUR.SP00.A")
    assert set(df["unit"]) == {"USD per 1 EUR"}
    assert set(df["series_id"]) == {"EXR.D.USD.EUR.SP00.A"}
    holidays = df[df["flag"] == "H"]
    assert len(holidays) and all(math.isnan(v) for v in holidays["value"])
    assert df["value"].notna().any()


def test_empty_reply_is_no_data(reply):
    reply(None)
    with pytest.raises(errors.NoDataError, match="XXX"):
        eurodata.get("fx", currency="XXX")


@pytest.mark.parametrize(
    ("kwargs", "error", "message"),
    [
        ({"indicator": "policy rate", "country": "LV"}, errors.CountryNotSupportedError, "Omit"),
        ({"indicator": "exchange rate"}, ValueError, "needs a currency"),
        ({"indicator": "exchange rate", "currency": "US/"}, ValueError, "three-letter"),
        ({"indicator": "policy rate", "currency": "USD"}, ValueError, "does not take"),
    ],
)
def test_bad_requests(kwargs, error, message):
    with pytest.raises(error, match=message):
        eurodata.get(**kwargs)


def test_get_series_quarterly_with_the_key_as_the_portal_shows_it(reply):
    calls = reply("ecb_series_quarterly.csv")
    key = "MNA.Q.Y.I9.W2.S1.S1.B.B1GQ._Z._Z._Z.EUR.LR.GY"
    df = eurodata.get_series("ecb", key.lower(), start="2025-11-15", end="2026-02")

    url, params = calls[0]
    assert url.endswith("/MNA/" + key.removeprefix("MNA."))
    assert (params["startPeriod"], params["endPeriod"]) == ("2025-Q4", "2026-Q1")
    assert [str(d.date()) for d in df["date"]] == ["2025-10-01", "2026-01-01"]
    assert set(df["country"]) == {"EA"}
    assert set(df["indicator"]) == {key}
    assert df["unit"].iloc[0].startswith("EUR; UNIT_MULT=1")


def test_get_series_saves_and_takes_the_slash_form(reply, tmp_path):
    calls = reply("ecb_usd_holiday.csv")
    eurodata.get_series("ecb", "EXR/D.USD.EUR.SP00.A", save=tmp_path / "usd.csv")
    assert calls[0][0].endswith("/EXR/D.USD.EUR.SP00.A")
    assert (tmp_path / "usd.csv").exists()


def test_get_series_refuses_several_series(reply):
    reply("ecb_series_two.csv")
    with pytest.raises(ValueError, match="several series"):
        eurodata.get_series("ecb", "EXR.M.USD+GBP.EUR.SP00.A")


@pytest.mark.parametrize(
    ("source", "key", "message"),
    [("eurostat", "EXR.D.USD", "only"), ("ecb", "EXR", "Bad key"), ("ecb", "EXR.D?x=1", "Bad key")],
)
def test_get_series_bad_requests(source, key, message):
    with pytest.raises(ValueError, match=message):
        eurodata.get_series(source, key)


def test_get_series_annual(monkeypatch):
    text = (
        "KEY,FREQ,TIME_PERIOD,OBS_VALUE,OBS_STATUS,UNIT\n"
        "EXR.A.JPY.EUR.SP00.A,A,2024,163.8,A,JPY\n"
    )  # hand-written: the ECB's columns, cut down to the ones read
    monkeypatch.setattr(http, "get_text", lambda url, params: text)
    df = eurodata.get_series("ecb", "EXR.A.JPY.EUR.SP00.A")
    assert str(df["date"].iloc[0].date()) == "2024-01-01"
    assert df["frequency"].iloc[0] == "A"
