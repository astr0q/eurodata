import pytest

import eurodata

pytestmark = pytest.mark.live


def test_eurostat_inflation():
    df = eurodata.get("inflation", country=["LV", "DE", "PL"], start="2015")
    assert set(df["country"]) == {"LV", "DE", "PL"}
    assert df["date"].min().year == 2015
    assert df["value"].notna().any()


def test_ecb_policy_rate_and_exchange_rate():
    assert eurodata.get("policy rate", start="2026")["value"].notna().all()
    assert eurodata.get("exchange rate", currency="USD", start="2026")["value"].notna().any()


def test_ecb_unknown_currency():
    with pytest.raises(eurodata.errors.NoDataError):
        eurodata.get("exchange rate", currency="XXX")


def test_latvia_cpi_and_hicp():
    cpi = eurodata.get("cpi", start="2026")
    assert cpi["value"].notna().any()
    own = eurodata.get("inflation", country="LV", source="latvia", start="2026")
    eu = eurodata.get("inflation", country="LV", start="2026")
    both = own.merge(eu, on="date", suffixes=("_csb", "_eurostat"))
    assert len(both) and (both["value_csb"] == both["value_eurostat"]).all()


@pytest.mark.parametrize("indicator", ["unemployment", "gdp"])
def test_eurostat_other_indicators(indicator):
    df = eurodata.get(indicator, country=["LV", "EA", "EU"], start="2025")
    assert set(df.loc[df["value"].notna(), "country"]) == {"LV", "EA", "EU"}
