"""MCP server: lets AI assistants call eurodata. Install with `pip install eurodata[mcp]`."""

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

import eurodata

_MAX_ROWS = 500  # keeps a daily series from flooding the assistant's context

server = MCPServer(
    "eurodata",
    instructions="Official European economic data from Eurostat, the ECB and Latvia. "
    "Call search_indicators if unsure of a name. Tell the user which source the figures are from.",
)


@server.tool()
def search_indicators(text: str = "") -> str:
    """List the available indicators matching `text`; empty text lists all of them."""
    return eurodata.search(text).to_csv(index=False)


@server.tool()
def get_data(
    indicator: str,
    countries: list[str] | None = None,
    start: str | None = None,
    end: str | None = None,
    currency: str | None = None,
    source: str | None = None,
    last: int | None = None,
) -> str:
    """Get official figures as CSV.

    Args:
        indicator: inflation (HICP), cpi (Latvia's national index), unemployment, gdp,
            government debt, budget balance, wage growth, house prices,
            policy rate (ECB, euro area) or exchange rate (per 1 EUR).
        countries: names or ISO codes, the averages "EA" (euro area) and "EU", or the groups
            "Baltics", "Nordics", "EU members" and "euro area members". Required for inflation,
            and the other Eurostat
            indicators; omit for policy rate, exchange rate and cpi.
        start: "2024", "2024-03" or "2024-03-31". Give it: without it you get the whole history.
        end: same formats, inclusive.
        currency: three letters such as "USD", for exchange rate only.
        source: force a source, such as "latvia".
        last: only the newest N published values per country; use 1 for "the latest figure".
    """
    try:
        df = eurodata.get(
            indicator,
            countries or None,
            start=start,
            end=end,
            currency=currency,
            source=source,
            last=last,
        )
    except (eurodata.errors.EurodataError, ValueError) as exc:
        raise ToolError(str(exc)) from exc  # other exceptions reach the assistant without text
    return _as_csv(df)


@server.tool()
def get_ecb_series(
    key: str, start: str | None = None, end: str | None = None, last: int | None = None
) -> str:
    """Get any ECB series as CSV, for data that get_data does not cover.

    Args:
        key: the series key from data.ecb.europa.eu, such as "EXR.M.USD.EUR.SP00.A".
            Do not guess keys: if unsure, ask the user for the key.
        start: "2024", "2024-03" or "2024-03-31".
        end: same formats, inclusive.
        last: only the newest N published values.
    """
    try:
        df = eurodata.get_series("ecb", key, start=start, end=end, last=last)
    except (eurodata.errors.EurodataError, ValueError) as exc:
        raise ToolError(str(exc)) from exc
    return _as_csv(df)


def _as_csv(df) -> str:
    note = ""
    if len(df) > _MAX_ROWS:
        note = f"# Only the latest {_MAX_ROWS} of {len(df)} rows. Narrow start and end.\n"
        df = df.sort_values("date", kind="stable").tail(_MAX_ROWS)
        df = df.sort_values(["country", "date"])
    return note + df.to_csv(index=False, date_format="%Y-%m-%d")


def main() -> None:
    server.run()  # over stdio


if __name__ == "__main__":
    main()
