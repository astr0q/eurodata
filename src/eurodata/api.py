"""The public functions."""

import difflib
import importlib
import logging
import re
from collections.abc import Iterable
from datetime import date
from pathlib import Path
from typing import Literal

import pandas as pd

from eurodata import catalog
from eurodata.countries import to_codes
from eurodata.errors import CountryNotSupportedError, NoDataError, SchemaError
from eurodata.sources import ecb
from eurodata.sources.base import Query

log = logging.getLogger("eurodata")

# Lets editors suggest the names. A test keeps it equal to catalog.toml.
Indicator = Literal[
    "inflation",
    "cpi",
    "policy rate",
    "exchange rate",
    "unemployment",
    "gdp",
    "government debt",
    "budget balance",
    "wage growth",
    "house prices",
]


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


def _dates(start: str | None, end: str | None) -> tuple[date | None, date | None]:
    first, final = _parse_date(start, end=False), _parse_date(end, end=True)
    if first and final and first > final:
        raise ValueError(f"start {start!r} is after end {end!r}.")
    return first, final


def _suffix(save: str | Path | None) -> str | None:
    """Check the file name before fetching, so a typo costs nothing."""
    suffix = None if save is None else Path(save).suffix.lower()
    if suffix not in (None, ".csv", ".xlsx"):
        raise ValueError(f"Cannot save to {str(save)!r}. Use a .csv or .xlsx file name.")
    return suffix


def _write(
    df: pd.DataFrame, save: str | Path | None, suffix: str | None, *, index: bool = False
) -> pd.DataFrame:
    try:
        if suffix == ".csv":
            df.to_csv(save, index=index, date_format="%Y-%m-%d")
        elif suffix == ".xlsx":
            _write_excel(df, save, index=index)
    except PermissionError as exc:  # Excel locks the files it has open
        raise PermissionError(
            f"Cannot write {str(save)!r}. If it is open in Excel, close it and try again."
        ) from exc
    return df


def _write_excel(df: pd.DataFrame, save: str | Path, *, index: bool) -> None:
    """A "Data" sheet that is readable as opened, and an "About" sheet with unit and source."""
    about = df.attrs if index else df.iloc[0]
    notes = pd.DataFrame(
        [(name, about[name]) for name in ("indicator", "unit", "frequency", "source")]
        + [("saved", f"{date.today()} with eurodata, https://github.com/astr0q/eurodata")]
    )
    with pd.ExcelWriter(save, engine="openpyxl") as book:
        df.to_excel(book, sheet_name="Data", index=index)
        notes.to_excel(book, sheet_name="About", index=False, header=False)
        book.sheets["Data"].freeze_panes = "B2"
        for cell in book.sheets["Data"]["A"][1:]:  # dates; pandas would show 00:00:00 too
            cell.number_format = "YYYY-MM-DD"
        for sheet in book.sheets.values():
            for column in sheet.iter_cols():
                texts = [str(c.value) for c in column if c.value is not None]
                texts = [t.removesuffix(" 00:00:00") for t in texts]
                width = max(map(len, texts), default=0) + 2
                sheet.column_dimensions[column[0].column_letter].width = width


def _check_last(last: int | None) -> None:
    if last is not None and (not isinstance(last, int) or isinstance(last, bool) or last < 1):
        raise ValueError(f"last must be a whole number of 1 or more, not {last!r}.")


def _latest(df: pd.DataFrame, last: int | None) -> pd.DataFrame:
    """The newest `last` published values of each country."""
    if last is None:
        return df
    df = df.dropna(subset=["value"]).groupby("country").tail(last).reset_index(drop=True)
    if df.empty:
        raise NoDataError("No published values in this date range. Try a wider one.")
    return df


def _widen(df: pd.DataFrame) -> pd.DataFrame:
    """One row per date, one column per country; what the lost columns said goes in attrs."""
    wide = df.pivot(index="date", columns="country", values="value")
    wide.columns = [str(code) for code in wide.columns]
    wide.attrs = {name: df[name].iat[0] for name in ("indicator", "unit", "frequency", "source")}
    return wide


def get(
    indicator: Indicator | str,
    country: str | Iterable[str] | None = None,
    start: str | None = None,
    end: str | None = None,
    source: str | None = None,
    currency: str | None = None,
    save: str | Path | None = None,
    last: int | None = None,
    wide: bool = False,
) -> pd.DataFrame:
    """Fetch an indicator as a table with the standard columns.

    Args:
        indicator: catalog id or alias, such as "inflation" or "HICP".
        country: a name or ISO code, a group ("Baltics", "Nordics", "EU members",
            "euro area members"), or a list of them. "EU" and "euro area" are the averages.
        start: first period wanted, "2015", "2015-03" or "2015-03-31".
        end: last period wanted, inclusive: "2015" includes all of 2015.
        source: force a source id, such as "eurostat".
        currency: for "exchange rate" only, a three-letter code such as "USD".
        save: also write the table to this .csv or .xlsx file.
        last: only the newest N published values of each country.
        wide: one row per date and one column per country, with the unit and source in `df.attrs`.

    Raises:
        EurodataError: unknown indicator or country, source unavailable, no data.
        ValueError: a badly formed argument.

    Examples:
        >>> get("inflation", ["LV", "DE"], start="2015")
        >>> get("unemployment", "Baltics", last=1)
        >>> get("gdp", "EU members", start="2020", wide=True)
        >>> get("exchange rate", currency="USD", start="2026-01", save="usd.csv")
    """
    suffix = _suffix(save)
    _check_last(last)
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
    countries = tuple(
        dict.fromkeys(code for name in names for code in to_codes(_text(name, "country")))
    )

    first, final = _dates(start, end)

    specs = [s for s in entry["sources"] if source is None or s["id"] == source]
    if not specs:
        known = ", ".join(s["id"] for s in entry["sources"])
        raise ValueError(f"{indicator_id!r} has no source {source!r}. Choose from: {known}.")

    # The first source that covers every requested country keeps them comparable.
    for spec in specs:
        module = importlib.import_module(f"eurodata.sources.{spec['id']}")
        if module.COUNTRIES.issuperset(countries):
            query = Query(indicator_id, spec, countries, first, final, currency)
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
            df = _latest(df, last)
            return _write(_widen(df) if wide else df, save, suffix, index=wide)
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
    last: int | None = None,
) -> pd.DataFrame:
    """Fetch any one series by its key, for data the catalog does not cover.

    Args:
        source: only "ecb" for now.
        key: as shown on data.ecb.europa.eu, "EXR.M.USD.EUR.SP00.A"; "EXR/M.USD..." also works.
        start, end, save, last: as in `get`.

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
    first, final = _dates(start, end)
    _check_last(last)
    return _write(_latest(ecb.fetch_series(flow, rest, first, final), last), save, suffix)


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
