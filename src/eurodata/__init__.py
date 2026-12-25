"""Official European economic data, asked for in plain words."""

from eurodata.api import get, get_series, search
from eurodata.http import clear_cache

__all__ = ["clear_cache", "get", "get_series", "search"]
