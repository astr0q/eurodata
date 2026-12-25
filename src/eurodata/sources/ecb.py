"""European Central Bank Data Portal (SDMX REST API, CSV replies)."""

import csv
import io

import pandas as pd

from eurodata import http
from eurodata.errors import NoDataError
from eurodata.schema import standardize
from eurodata.sources.base import Query

URL = "https://data-api.ecb.europa.eu/service/data/"

COUNTRIES = frozenset({"EA"})


def fetch(query: Query) -> pd.DataFrame:
    spec = query.spec
    flow, key = spec["dataset"], spec["key"].format(currency=query.currency)
    params = {"format": "csvdata"}
    if query.start:
        params["startPeriod"] = query.start.isoformat()
    if query.end:
        params["endPeriod"] = query.end.isoformat()

    rows = [
        {
            "date": row["TIME_PERIOD"],
            "country": "EA",
            "indicator": query.indicator,
            "value": row["OBS_VALUE"] or "nan",  # holidays come as empty values
            "unit": spec["unit"].format(currency=query.currency),
            "frequency": spec["frequency"],
            "source": "ecb",
            "series_id": row["KEY"],
            "flag": None if row["OBS_STATUS"] == "A" else row["OBS_STATUS"],  # A is "normal"
        }
        for row in csv.DictReader(io.StringIO(http.get_text(f"{URL}{flow}/{key}", params)))
    ]
    if not rows:
        hint = f" Check the currency code {query.currency!r}." if query.currency else ""
        raise NoDataError(f"The ECB has no data in this date range.{hint}")
    return standardize(pd.DataFrame(rows))
