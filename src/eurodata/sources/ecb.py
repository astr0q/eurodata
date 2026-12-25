"""European Central Bank Data Portal (SDMX REST API, CSV replies)."""

import csv
import io
from datetime import date

import pandas as pd

from eurodata import http
from eurodata.errors import NoDataError, SchemaError
from eurodata.schema import standardize
from eurodata.sources.base import Query

URL = "https://data-api.ecb.europa.eu/service/data/"

COUNTRIES = frozenset({"EA"})

# ECB area codes for the euro area and the EU. Other codes are passed through.
_AREAS = {"U2": "EA", "I8": "EA", "I9": "EA", "D0": "EU", "B6": "EU"}


def _period(day: date, frequency: str) -> str:
    """The period holding `day` as SDMX writes it, so the ECB includes that whole period."""
    if frequency == "M":
        return f"{day:%Y-%m}"
    if frequency == "Q":
        return f"{day.year}-Q{(day.month + 2) // 3}"
    if frequency == "A":
        return str(day.year)
    return day.isoformat()


def _rows(flow: str, key: str, start: date | None, end: date | None) -> list[dict[str, str]]:
    """The observations as the ECB sends them, or [] if there are none."""
    params = {"format": "csvdata"}
    frequency = key.split(".")[0]  # the first position of an ECB key
    if start:
        params["startPeriod"] = _period(start, frequency)
    if end:
        params["endPeriod"] = _period(end, frequency)
    return list(csv.DictReader(io.StringIO(http.get_text(f"{URL}{flow}/{key}", params))))


def fetch_series(flow: str, key: str, start: date | None, end: date | None) -> pd.DataFrame:
    """Any single ECB series as the standard table, described by the ECB's own codes."""
    found = _rows(flow, key, start, end)
    if not found:
        raise NoDataError(
            f"The ECB has no data for {flow}/{key} in this date range. Check the key at "
            "https://data.ecb.europa.eu"
        )
    if len({row["KEY"] for row in found}) > 1:
        raise ValueError(f"{flow}/{key} matches several series. Give one value in every position.")

    rows = []
    for row in found:
        frequency = {"B": "D"}.get(row["FREQ"], row["FREQ"])  # B is business days
        if frequency not in ("D", "M", "Q", "A"):
            raise SchemaError(f"Frequency {row['FREQ']!r} of {flow}/{key} is not supported yet.")
        area = row.get("REF_AREA") or "U2"  # exchange rates have no area: they are euro area
        # The ECB's own codes, not interpreted. Datasets name the unit column differently.
        unit = row.get("UNIT") or row.get("UNIT_MEASURE") or "not given"
        if row.get("UNIT_MULT") not in (None, "", "0"):
            unit += f"; UNIT_MULT={row['UNIT_MULT']}"
        if row.get("TRANSFORMATION") not in (None, "", "N"):
            unit += f"; TRANSFORMATION={row['TRANSFORMATION']}"
        rows.append(
            {
                # pandas calls annual "Y"
                "date": pd.Period(
                    row["TIME_PERIOD"], freq={"A": "Y"}.get(frequency, frequency)
                ).start_time,
                "country": _AREAS.get(area, area),
                "indicator": row["KEY"],
                "value": row["OBS_VALUE"] or "nan",
                "unit": unit,
                "frequency": frequency,
                "source": "ecb",
                "series_id": row["KEY"],
                "flag": None if row["OBS_STATUS"] == "A" else row["OBS_STATUS"],
            }
        )
    return standardize(pd.DataFrame(rows))


def fetch(query: Query) -> pd.DataFrame:
    spec = query.spec
    flow, key = spec["dataset"], spec["key"].format(currency=query.currency)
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
        for row in _rows(flow, key, query.start, query.end)
    ]
    if not rows:
        hint = f" Check the currency code {query.currency!r}." if query.currency else ""
        raise NoDataError(f"The ECB has no data in this date range.{hint}")
    return standardize(pd.DataFrame(rows))
