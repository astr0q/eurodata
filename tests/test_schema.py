import math

import pandas as pd
import pytest

from eurodata.errors import NoDataError, SchemaError
from eurodata.schema import COLUMNS, standardize


def table(**overrides):
    data = {
        "date": ["2024-02-01", "2024-01-01", "2024-01-01"],
        "country": ["LV", "LV", "DE"],
        "indicator": "inflation",
        "value": [1.5, None, 3],
        "unit": "% change, year on year",
        "frequency": "M",
        "source": "eurostat",
        "series_id": "key",
        "flag": [None, "p", None],
    }
    return pd.DataFrame(data | overrides)


def test_orders_types_and_sorting():
    df = standardize(table()[list(reversed(COLUMNS))])
    assert tuple(df.columns) == COLUMNS
    assert list(df["country"]) == ["DE", "LV", "LV"]
    assert df["date"].iloc[1] < df["date"].iloc[2]
    assert df["value"].dtype == "float64"
    assert math.isnan(df["value"].iloc[1])
    assert pd.isna(df["flag"].iloc[0])


def test_empty_table_is_no_data():
    with pytest.raises(NoDataError):
        standardize(table().iloc[:0])


@pytest.mark.parametrize(
    "bad",
    [
        {"extra": 1},
        {"unit": ["a", "b", "a"]},
        {"frequency": "B"},
        {"frequency": "Q"},  # February is not the start of a quarter
        {"country": ["lv", "LV", "DE"]},
        {"date": "2024-01-01"},  # duplicate country and date
        {"value": ["x", 1, 2]},
        {"series_id": None},
    ],
)
def test_rejects_broken_tables(bad):
    with pytest.raises(SchemaError):
        standardize(table(**bad))
