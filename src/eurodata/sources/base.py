"""The interface each source implements.

A source is a module `eurodata/sources/<id>.py` with the two names declared on `Source`.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any, Protocol

import pandas as pd


@dataclass(frozen=True)
class Query:
    """A request that is already resolved: nothing here needs guessing."""

    indicator: str  # catalog id
    spec: Mapping[str, Any]  # this source's block of the catalog entry
    countries: tuple[str, ...]  # ISO alpha-2, "EA" or "EU"
    start: date | None = None  # first day wanted, inclusive
    end: date | None = None  # last day wanted, inclusive
    currency: str | None = None  # exchange rates only


class Source(Protocol):
    COUNTRIES: frozenset[str]
    """Area codes this source can serve, used to choose a source."""

    def fetch(self, query: Query) -> pd.DataFrame:
        """Return the data as `eurodata.schema.standardize(...)` output.

        The adapter translates country codes to the source's own (Eurostat
        writes Greece as EL) and back again.
        """
        ...
