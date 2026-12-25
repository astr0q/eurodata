"""Reading JSON-stat 2.0, the format of both Eurostat and the Latvian portal."""

import itertools
import math
from collections.abc import Iterator
from typing import Any


def cells(data: dict) -> Iterator[tuple[dict[str, str], float, str | None]]:
    """Yield (dimension codes, value or NaN, status or None) for every cell of the cube.

    `value` and `status` may be a list, or a sparse object keyed by position.
    """
    codes = []
    for dim in data["id"]:
        index = data["dimension"][dim]["category"]["index"]
        codes.append(sorted(index, key=index.get) if isinstance(index, dict) else index)
    for position, cell in enumerate(itertools.product(*codes)):
        value = _at(data.get("value"), position)
        yield (
            dict(zip(data["id"], cell, strict=True)),
            math.nan if value is None else value,
            _at(data.get("status"), position),
        )


def _at(values: Any, position: int) -> Any:
    if isinstance(values, list):
        return values[position]
    return (values or {}).get(str(position))
