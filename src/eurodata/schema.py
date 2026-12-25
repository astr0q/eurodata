"""The one output table that every source returns."""

import pandas as pd

from eurodata.errors import NoDataError, SchemaError

COLUMNS = (
    "date",  # datetime, first day of the period
    "country",  # ISO 3166 alpha-2, "EA" or "EU"
    "indicator",  # catalog id
    "value",  # float, NaN when missing
    "unit",  # text
    "frequency",  # "D", "M", "Q" or "A"
    "source",  # source id
    "series_id",  # original key at the source
    "flag",  # source's note (provisional, break...), missing if none
)
_TEXT = ("country", "indicator", "unit", "frequency", "source", "series_id")


def standardize(df: pd.DataFrame) -> pd.DataFrame:
    """Return `df` with the standard types, column order and sorting.

    Raises NoDataError for an empty table and SchemaError for a table that
    breaks the format. Missing values are kept as NaN, never filled.
    """
    if set(df.columns) != set(COLUMNS) or len(df.columns) != len(COLUMNS):
        raise SchemaError(f"Expected columns {list(COLUMNS)}, got {list(df.columns)}.")
    if df.empty:
        raise NoDataError("No data for this request. Try a wider date range or another source.")

    df = df[list(COLUMNS)].copy()
    try:
        df["date"] = pd.to_datetime(df["date"]).astype("datetime64[ns]")
        df["value"] = df["value"].astype("float64")
    except (ValueError, TypeError) as exc:
        raise SchemaError(f"Bad date or value: {exc}") from exc

    required = ["date", *_TEXT]
    if df[required].isna().any().any():
        raise SchemaError(f"Columns {required} must not have missing entries.")
    if not df["country"].str.fullmatch("[A-Z][A-Z0-9]").all():
        raise SchemaError("Country must be a two-character upper-case area code.")
    for column in ("indicator", "unit", "frequency", "source"):
        if df[column].nunique() != 1:
            found = sorted(df[column].unique())
            raise SchemaError(f"One result must not mix values of '{column}': {found}.")

    frequency = df["frequency"].iat[0]
    if frequency not in ("D", "M", "Q", "A"):
        raise SchemaError(f"Unknown frequency '{frequency}'. Use D, M, Q or A.")
    period_start = df["date"].dt.to_period("Y" if frequency == "A" else frequency).dt.start_time
    if (df["date"] != period_start).any():
        raise SchemaError(f"Every date must be the first day of its '{frequency}' period.")
    if df.duplicated(["country", "date"]).any():
        raise SchemaError("More than one value for the same country and date.")

    for column in (*_TEXT, "flag"):
        df[column] = df[column].astype("string")
    return df.sort_values(["country", "date"], ignore_index=True)
