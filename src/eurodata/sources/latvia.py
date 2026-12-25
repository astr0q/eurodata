"""Official Statistics Portal of Latvia (Central Statistical Bureau), PxWeb API v2."""

import math
import time
from collections import deque

import pandas as pd

from eurodata import http, jsonstat
from eurodata.errors import NoDataError, SchemaError
from eurodata.schema import standardize
from eurodata.sources.base import Query

URL = "https://api.stat.gov.lv/api/v2/tables/{}/data"

COUNTRIES = frozenset({"LV"})

# The API allows 30 requests per 10 seconds per IP address.
_recent: deque[float] = deque(maxlen=30)


def _throttle() -> None:
    if len(_recent) == _recent.maxlen:
        time.sleep(max(0.0, _recent[0] + 10 - time.monotonic()))
    _recent.append(time.monotonic())


def fetch(query: Query) -> pd.DataFrame:
    spec = query.spec
    if spec["frequency"] != "M":  # other period formats arrive with their first indicator
        raise SchemaError(f"Latvia adapter does not handle frequency {spec['frequency']} yet.")
    # ponytail: one series over all periods is a few hundred cells. Split the request here
    # if a catalog entry ever nears the API limit of 10,000.
    params = {"lang": "en", "outputFormat": "json-stat2", "valueCodes[TIME]": "*"}
    params |= {f"valueCodes[{name}]": code for name, code in spec["filters"].items()}
    _throttle()
    data = http.get_json(URL.format(spec["dataset"]), params)

    if any(s > 1 for d, s in zip(data["id"], data["size"], strict=True) if d != "TIME"):
        raise SchemaError("Catalog filters leave more than one series.")
    rows = []
    for point, value, status in jsonstat.cells(data):
        day = pd.Timestamp(f"{point['TIME'].replace('M', '-')}-01")  # "2026M11"
        # A month counts if `start` or `end` falls inside it.
        if query.start and day < pd.Timestamp(query.start).replace(day=1):
            continue
        if query.end and day > pd.Timestamp(query.end):
            continue
        rows.append(
            {
                "date": day,
                "country": "LV",
                "indicator": query.indicator,
                "value": value,
                "unit": spec["unit"],
                "frequency": spec["frequency"],
                "source": "latvia",
                "series_id": f"{spec['dataset']}/"
                + ".".join(point[d] for d in data["id"] if d != "TIME"),
                "flag": status,
            }
        )
    if all(math.isnan(row["value"]) for row in rows):
        raise NoDataError("The Latvian portal has no data for these dates.")
    return standardize(pd.DataFrame(rows))
