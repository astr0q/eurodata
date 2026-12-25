"""The public functions."""

import difflib
import importlib
import logging
import re
from collections.abc import Iterable
from datetime import date
from pathlib import Path

import pandas as pd

from eurodata import catalog
from eurodata.countries import to_code
from eurodata.errors import CountryNotSupportedError, SchemaError
from eurodata.sources import ecb
from eurodata.sources.base import Query

log = logging.getLogger("eurodata")


def _text(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{name} must be text, not {type(value).__name__}.")
    return value


def _parse_date(value: str | None, *, end: bool) -> date | None:
    """'2015', '2015-03' or '2015-03-31' as the first (or last) day it covers."""
    if value is None:
        return None
    text = str(value)
    if not re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?)?", text):
        raise ValueError(f"Bad date {value!r}. Use '2015', '2015-03' or '2015-03-31'.")
    try:
        period = pd.Period(text, freq={4: "Y", 7: "M", 10: "D"}[len(text)])
    except ValueError as exc:  # such as month 13 or 30 February
        raise ValueError(f"Bad date {value!r}: there is no such date.") from exc
    return (period.end_time if end else period.start_time).date()


def _suffix(save: str | Path | None) -> str | None:
    """Check the file name before fetching, so a typo costs nothing."""
    suffix = None if save is None else Path(save).suffix.lower()
    if suffix not in (None, ".csv", ".xlsx"):
        raise ValueError(f"Cannot save to {str(save)!r}. Use a .csv or .xlsx file name.")
    return suffix


def _write(df: pd.DataFrame, save: str | Path | None, suffix: str | None) -> pd.DataFrame:
    if suffix == ".csv":
        df.to_csv(save, index=False, date_format="%Y-%m-%d")
    elif suffix == ".xlsx":
        df.to_excel(save, index=False)
    return df


def get(
    indicator: str,
    country: str | Iterable[str] | None = None,
    start: str | None = None,
    end: str | None = None,
    source: str | None = None,
    currency: str | None = None,
    save: str | Path | None = None,
) -> pd.DataFrame:
    """Fetch an indicator as a table with the standard columns.

    Args:
        indicator: catalog id or alias, such as "inflation" or "HICP".
        country: a name or ISO code, or a list of them.
        start: first period wanted, "2015", "2015-03" or "2015-03-31".
        end: last period wanted, inclusive: "2015" includes all of 2015.
        source: force a source id, such as "eurostat".
        currency: for "exchange rate" only, a three-letter code such as "USD".
        save: also write the table to this .csv or .xlsx file.

    Raises:
        EurodataError: unknown indicator or country, source unavailable, no data.
        ValueError: a badly formed argument.
    """
    suffix = _suffix(save)
    indicator_id, entry = catalog.resolve(_text(indicator, "indicator"))

    if entry.get("needs_currency"):
        if currency is None:
            raise ValueError(f"{indicator_id!r} needs a currency, for example currency='USD'.")
        currency = _text(currency, "currency").strip().upper()
        if not re.fullmatch("[A-Z]{3}", currency):
            raise ValueError(f"Bad currency {currency!r}. Use a three-letter code such as 'USD'.")
    elif currency is not None:
        raise ValueError(f"{indicator_id!r} does not take a currency.")

    if country is None:
        country = entry.get("default_country")
        if country is None:
            raise ValueError(f"{indicator_id!r} needs a country, for example country='Latvia'.")
    names = [country] if isinstance(country, str) else list(country)
    if not names:
        raise ValueError("The country list is empty.")
    countries = tuple(dict.fromkeys(to_code(_text(name, "country")) for name in names))

    first, last = _parse_date(start, end=False), _parse_date(end, end=True)
    if first and last and first > last:
        raise ValueError(f"start {start!r} is after end {end!r}.")

    specs = [s for s in entry["sources"] if source is None or s["id"] == source]
    if not specs:
        known = ", ".join(s["id"] for s in entry["sources"])
        raise ValueError(f"{indicator_id!r} has no source {source!r}. Choose from: {known}.")

    # The first source that covers every requested country keeps them comparable.
    for spec in specs:
        module = importlib.import_module(f"eurodata.sources.{spec['id']}")
        if module.COUNTRIES.issuperset(countries):
            query = Query(indicator_id, spec, countries, first, last, currency)
            try:
                df = module.fetch(query)
            except (KeyError, IndexError, TypeError) as exc:  # the reply changed shape
                raise SchemaError(
                    f"Unexpected reply from {spec['id']} for {indicator_id!r} ({exc!r}). "
                    "The source may have changed its format: please report this."
                ) from exc
            missing = set(countries) - set(df.loc[df["value"].notna(), "country"])
            if missing:
                log.warning("No %s data for: %s.", indicator_id, ", ".join(sorted(missing)))
            return _write(df, save, suffix)
    default = entry.get("default_country")
    hint = f" Omit country to get the {default} figure." if default else ""
    raise CountryNotSupportedError(
        f"No single source has {indicator_id!r} for all of: {', '.join(countries)}.{hint}"
    )


def get_series(
    source: str,
    key: str,
    start: str | None = None,
    end: str | None = None,
    save: str | Path | None = None,
) -> pd.DataFrame:
    """Fetch any one series by its key, for data the catalog does not cover.

    Args:
        source: only "ecb" for now.
        key: as shown on data.ecb.europa.eu, "EXR.M.USD.EUR.SP00.A"; "EXR/M.USD..." also works.
        start, end, save: as in `get`.

    The table has the same columns as `get`. `indicator` is the series key and `unit` is the
    ECB's own unit code. No ECB key is checked against the catalog.
    """
    if source != "ecb":
        raise ValueError(f"get_series supports only source 'ecb', not {source!r}.")
    match = re.fullmatch(r"([A-Za-z0-9]+)[./]([A-Za-z0-9_.+]+)", _text(key, "key").strip())
    if not match:
        raise ValueError(f"Bad key {key!r}. Use the form 'EXR.M.USD.EUR.SP00.A'.")
    flow, rest = (part.upper() for part in match.groups())
    suffix = _suffix(save)
    first, last = _parse_date(start, end=False), _parse_date(end, end=True)
    if first and last and first > last:
        raise ValueError(f"start {start!r} is after end {end!r}.")
    return _write(ecb.fetch_series(flow, rest, first, last), save, suffix)


def search(text: str) -> pd.DataFrame:
    """Find indicators by title or alias. search("") lists them all."""
    wanted = catalog.normalise(_text(text, "search text"))
    names = {
        indicator: [
            catalog.normalise(n) for n in (indicator, entry["title"], *entry.get("aliases", []))
        ]
        for indicator, entry in catalog.load().items()
    }
    found = [i for i, known in names.items() if any(wanted in name for name in known)]
    if not found:  # forgive a typo
        found = [i for i, known in names.items() if difflib.get_close_matches(wanted, known)]
    rows = [
        {
            "indicator": i,
            "title": catalog.load()[i]["title"],
            "sources": ", ".join(s["id"] for s in catalog.load()[i]["sources"]),
        }
        for i in found
    ]
    return pd.DataFrame(rows, columns=["indicator", "title", "sources"])
