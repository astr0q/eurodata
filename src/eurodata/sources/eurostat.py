"""Eurostat dissemination API (JSON-stat 2.0)."""

import math
from datetime import date

import pandas as pd

from eurodata import http, jsonstat
from eurodata.errors import NoDataError, SchemaError
from eurodata.schema import standardize
from eurodata.sources.base import Query

URL = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"

# Our codes that Eurostat writes differently.
_TO_EUROSTAT = {"GR": "EL", "GB": "UK", "EU": "EU27_2020"}

COUNTRIES = frozenset(
    "AL AT BA BE BG CH CY CZ DE DK EA EE ES EU FI FR GB GE GR HR HU IE IS IT JP LT LU LV MD "
    "ME MK MT NL NO PL PT RO RS SE SI SK TR US XK".split()
)


def fetch(query: Query) -> pd.DataFrame:
    spec = query.spec
    # A dataset may name an area differently, such as EA21 for the euro area.
    geo = {c: spec.get("geo", {}).get(c, _TO_EUROSTAT.get(c, c)) for c in query.countries}
    params = [*spec["filters"].items()]
    params += [("geo", code) for code in geo.values()]
    if query.start:
        params.append(("sinceTimePeriod", _period(query.start, spec["frequency"])))
    if query.end:
        params.append(("untilTimePeriod", _period(query.end, spec["frequency"])))
    ours = {theirs: code for code, theirs in geo.items()}
    return _parse(http.get_json(URL + spec["dataset"], params), query, ours)


def _period(day: date, frequency: str) -> str:
    """The period holding `day`, as Eurostat writes it: 2026-03 or 2026-Q1."""
    if frequency == "M":
        return f"{day:%Y-%m}"
    if frequency == "Q":
        return f"{day.year}-Q{(day.month + 2) // 3}"
    if frequency == "A":
        return str(day.year)
    raise SchemaError(f"Eurostat adapter does not handle frequency {frequency}.")


def _parse(data: dict, query: Query, ours: dict[str, str]) -> pd.DataFrame:
    """Turn a JSON-stat cube into the standard table."""
    frequency = query.spec["frequency"]
    period = {"A": "Y"}.get(frequency, frequency)  # pandas calls annual "Y"
    if any(
        size > 1
        for dim, size in zip(data["id"], data["size"], strict=True)
        if dim not in ("geo", "time")
    ):
        raise SchemaError("Catalog filters leave more than one series per country.")

    rows = [
        {
            "date": pd.Period(point["time"], freq=period).start_time,
            "country": ours[point["geo"]],
            "indicator": query.indicator,
            "value": value,
            "unit": query.spec["unit"],
            "frequency": query.spec["frequency"],
            "source": "eurostat",
            "series_id": f"{query.spec['dataset']}/"
            + ".".join(point[d] for d in data["id"] if d != "time"),
            "flag": status,
        }
        for point, value, status in jsonstat.cells(data)
    ]
    if all(math.isnan(row["value"]) for row in rows):
        raise NoDataError("Eurostat has no data for these countries and dates.")
    return standardize(pd.DataFrame(rows))
