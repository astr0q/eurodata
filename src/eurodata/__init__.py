"""Official European economic data, asked for in plain words.

Examples:
    >>> import eurodata
    >>> eurodata.get("inflation", "Latvia")
    >>> eurodata.get("inflation", "Baltics", last=1)             # newest figure per country
    >>> eurodata.get("gdp", "EU members", "2020", wide=True)     # one column per country
    >>> eurodata.get("exchange rate", currency="USD")            # USD per 1 EUR
    >>> eurodata.get("house prices", "LV", save="prices.xlsx")   # or .csv

Functions:
    get          an indicator as a pandas DataFrame
    get_series   any ECB series by its key
    search       find indicators; search("") lists them all
    clear_cache  forget saved replies (they are kept for one day)

Indicators:
    inflation, cpi, policy rate, exchange rate, unemployment, gdp, government debt,
    budget balance, wage growth, house prices

Settings:
    eurodata.http.TIMEOUT = 180    wait longer for a slow source (seconds)
    eurodata.http.CACHE_TTL = 0    turn the cache off

Errors are eurodata.errors.EurodataError, or ValueError/TypeError for a bad argument.
"""

from eurodata.api import get, get_series, search
from eurodata.http import clear_cache

__version__ = "0.2.0"
__all__ = ["clear_cache", "get", "get_series", "search"]
