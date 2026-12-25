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
) -> str:
    """Get official figures as CSV.

    Args:
        indicator: inflation (HICP), cpi (Latvia's national index), unemployment, gdp,
            policy rate (ECB, euro area) or exchange rate (per 1 EUR).
        countries: names or ISO codes, also "EA" (euro area) and "EU". Required for inflation,
            unemployment and gdp; omit for policy rate, exchange rate and cpi.
        start: "2024", "2024-03" or "2024-03-31". Give it: without it you get the whole history.
        end: same formats, inclusive.
        currency: three letters such as "USD", for exchange rate only.
        source: force a source, such as "latvia".
    """
    try:
        df = eurodata.get(
            indicator, countries or None, start=start, end=end, currency=currency, source=source
        )
    except (eurodata.errors.EurodataError, ValueError) as exc:
        raise ToolError(str(exc)) from exc  # other exceptions reach the assistant without text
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
