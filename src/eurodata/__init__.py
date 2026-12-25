"""Official European economic data, asked for in plain words."""

from eurodata.api import get, search
from eurodata.http import clear_cache

__all__ = ["clear_cache", "get", "search"]
