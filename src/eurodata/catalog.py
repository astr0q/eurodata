"""The curated indicator catalog."""

import difflib
import tomllib
from functools import cache
from importlib.resources import files
from typing import Any

from eurodata.errors import UnknownIndicatorError


@cache
def load() -> dict[str, dict[str, Any]]:
    return tomllib.loads((files("eurodata") / "catalog.toml").read_text(encoding="utf-8"))


def normalise(text: str) -> str:
    return " ".join(text.lower().split())


def resolve(text: str) -> tuple[str, dict[str, Any]]:
    """Return (indicator id, catalog entry) for an id or alias."""
    names = {}
    for indicator, entry in load().items():
        for name in (indicator, *entry.get("aliases", [])):
            names[normalise(name)] = indicator
    wanted = normalise(text)
    if wanted in names:
        return names[wanted], load()[names[wanted]]
    close = difflib.get_close_matches(wanted, names, n=3)
    hint = (
        f"Did you mean {', '.join(map(repr, close))}?"
        if close
        else (f"Available: {', '.join(load())}.")
    )
    raise UnknownIndicatorError(f"Unknown indicator {text!r}. {hint}")
