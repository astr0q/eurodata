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
