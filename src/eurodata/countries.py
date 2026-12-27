"""Country names and codes to ISO 3166 alpha-2 (plus EA and EU)."""

import difflib

from eurodata.errors import UnknownCountryError

_NAMES = {
    "AL": "albania", "BA": "bosnia and herzegovina,bosnia", "JP": "japan", "MD": "moldova",
    "AT": "austria", "BE": "belgium", "BG": "bulgaria", "CH": "switzerland",
    "CY": "cyprus", "CZ": "czechia,czech republic", "DE": "germany", "DK": "denmark",
    "EE": "estonia", "ES": "spain", "FI": "finland", "FR": "france",
    "GB": "united kingdom,uk,great britain", "GE": "georgia", "GR": "greece,el", "HR": "croatia",
    "HU": "hungary", "IE": "ireland", "IS": "iceland", "IT": "italy", "LT": "lithuania",
    "LU": "luxembourg", "LV": "latvia", "ME": "montenegro", "MK": "north macedonia",
    "MT": "malta", "NL": "netherlands,holland", "NO": "norway", "PL": "poland", "PT": "portugal",
    "RO": "romania", "RS": "serbia", "SE": "sweden", "SI": "slovenia", "SK": "slovakia",
    "TR": "turkey,türkiye", "US": "united states,usa", "XK": "kosovo",
    "EA": "euro area,eurozone", "EU": "european union",
}  # fmt: skip
_LOOKUP = {name: code for code, names in _NAMES.items() for name in names.split(",")}
_LOOKUP |= {code.lower(): code for code in _NAMES}

# "EU" and "euro area" are the averages; these are the countries themselves.
_EURO = "AT BE BG CY DE EE ES FI FR GR HR IE IT LT LU LV MT NL PT SI SK"
_GROUPS = {
    "baltics,baltic states": "EE LV LT",
    "nordics,nordic countries": "DK FI IS NO SE",
    "euro area members,euro area countries": _EURO,
    "eu members,eu countries": f"{_EURO} CZ DK HU PL RO SE",
}
_GROUPS = {name: tuple(v.split()) for names, v in _GROUPS.items() for name in names.split(",")}


def to_codes(name: str) -> tuple[str, ...]:
    """'Baltics' gives ('EE', 'LV', 'LT'); a single country gives one code."""
    return _GROUPS.get(" ".join(name.lower().split())) or (to_code(name),)


def to_code(country: str) -> str:
    """'Latvia', 'latvia' or 'LV' all give 'LV'."""
    wanted = " ".join(country.lower().split())
    if wanted in _LOOKUP:
        return _LOOKUP[wanted]
    close = difflib.get_close_matches(wanted, [*_LOOKUP, *_GROUPS], n=3)
    hint = f" Did you mean {', '.join(n.title() for n in close)}?" if close else ""
    raise UnknownCountryError(f"Unknown country {country!r}.{hint} Use a name or ISO code.")
