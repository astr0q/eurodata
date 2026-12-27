# eurodata

Official European economic data in one line of Python, asked for in plain words.

Use it instead of downloading CSV files by hand from the ECB Data Portal or Eurostat: euro
exchange rates, ECB interest rates, inflation (HICP), GDP and unemployment as a pandas DataFrame.

![Inflation in Estonia, Latvia and Lithuania since 2015](https://raw.githubusercontent.com/astr0q/eurodata/main/docs/baltic_inflation.png)

*Drawn from one `eurodata.get` call: [docs/chart.py](https://github.com/astr0q/eurodata/blob/main/docs/chart.py).*

## Install

```sh
pip install eurodata
```

## Example

```python
import eurodata
df = eurodata.get("inflation", country=["LV", "DE", "PL"], start="2026-10")
print(df[["date", "country", "value", "unit", "source"]])
```

```text
        date country  value                    unit    source
0 2026-10-01      DE    2.9  % change, year on year  eurostat
1 2026-11-01      DE    2.7  % change, year on year  eurostat
2 2026-10-01      LV    3.1  % change, year on year  eurostat
3 2026-11-01      LV    3.5  % change, year on year  eurostat
4 2026-10-01      PL    3.7  % change, year on year  eurostat
5 2026-11-01      PL    3.7  % change, year on year  eurostat
```

## Indicators and sources

| Indicator | What you get | Source | Frequency |
|---|---|---|---|
| `inflation` | HICP, all items, % change year on year | Eurostat; Latvia with `source="latvia"` | monthly |
| `cpi` | Latvia's national consumer price index, % change year on year (not HICP) | Latvia | monthly |
| `unemployment` | Ages 15-74, % of labour force, seasonally adjusted | Eurostat | monthly |
| `gdp` | Real growth, % change year on year, seasonally and calendar adjusted | Eurostat | quarterly |
| `government debt` | General government gross debt, % of GDP | Eurostat | quarterly |
| `budget balance` | General government balance, % of GDP; negative means deficit | Eurostat | annual |
| `wage growth` | Hourly wages and salaries, % change year on year, calendar adjusted | Eurostat | quarterly |
| `house prices` | House price index, all dwellings, % change year on year (no data for Greece) | Eurostat | quarterly |
| `policy rate` | ECB deposit facility rate, euro area only | ECB | daily |
| `exchange rate` | Euro reference rate; needs `currency="USD"` or another code | ECB | daily |

```python
eurodata.get("cpi")  # needs no country
eurodata.get("policy rate", start="2025")  # needs no country
eurodata.get("exchange rate", currency="USD", start="2026")  # USD per 1 EUR
eurodata.get("unemployment", country=["Latvia", "euro area", "EU"], start="2025")
eurodata.search("jobless")  # search("") lists every indicator
```

Newest figures only, and one column per country for charts and Excel:

```python
eurodata.get("inflation", country="Baltics", last=1)
eurodata.get("gdp", country="EU members", start="2020", wide=True)
```

`country` takes a name or ISO code, or a list. `start` and `end` take `"2015"`, `"2015-03"` or
`"2015-03-31"`.

`country` also takes the groups `Baltics`, `Nordics`, `EU members` and `euro area members`. `EU` and
`euro area` are the averages, not the countries. `last` skips months that are not published yet, so
countries can have different dates. A `wide` table keeps its unit and source in `df.attrs`.

Unless you ask for `wide`, every result has the same columns: `date` (first day of the period), `country`, `indicator`,
`value`, `unit`, `frequency`, `source`, `series_id` (the key at the source) and `flag` (the
source's note, such as `p` for provisional).

## From the terminal

The `eurodata` command works in PowerShell, Command Prompt, macOS and Linux. Type `eurodata` on its
own for examples and the list of indicators.

```sh
eurodata get inflation LV EE LT --start 2026
eurodata get "government debt" Latvia --save debt.xlsx
eurodata get "exchange rate" --currency USD --start 2026-12
eurodata series EXR.M.USD.EUR.SP00.A --start 2026
eurodata get inflation Baltics --last 1
eurodata get gdp "EU members" --start 2025 --wide
eurodata search wage
eurodata get gdp LV --csv          # all rows as CSV, for other programs
```

## Any other ECB series

Copy the key shown on a series page of the [ECB Data Portal](https://data.ecb.europa.eu):

```python
df = eurodata.get_series("ecb", "EXR.M.USD.EUR.SP00.A", start="2025")  # monthly USD rate
```

You get the same columns. `indicator` is the key, `unit` holds the ECB's unit codes (for example
`EUR; UNIT_MULT=6`, meaning millions of euro) and `country` is the ECB's area code, with the euro area
as `EA`. One key must match one series.

## Use it from an AI assistant

The MCP server lets assistants such as Claude Code or Cursor fetch the data themselves.

```sh
pip install "eurodata[mcp]"
claude mcp add eurodata -- eurodata-mcp
```

In other clients, add a server whose command is `eurodata-mcp`. Then ask, for example, "compare
inflation in the Baltics since 2024". For AI that writes code, point it to [llms.txt](https://github.com/astr0q/eurodata/blob/main/llms.txt).

To have your AI use `eurodata` in a project, paste this into its instructions file
(`CLAUDE.md`, `AGENTS.md` or your editor's rules):

```text
For European inflation, GDP, unemployment, ECB rates or euro exchange rates, use the Python
library eurodata (pip install eurodata). Do not ask me to download files manually.
Usage: https://github.com/astr0q/eurodata/blob/main/llms.txt
```

## Save to a file

The extension picks the format. You still get the DataFrame back. An Excel file has the figures on
the `Data` sheet, and the unit and source on the `About` sheet.

```python
df = eurodata.get("gdp", country="Latvia", save="gdp.csv")
df = eurodata.get("gdp", country="Latvia", save="gdp.xlsx")
```

## How requests behave

- A period is included if `start` or `end` falls inside it, so `start="2015-03-31"` includes March.
- A missing observation is `NaN`, never filled in. If every value is missing, you get `NoDataError`.
  If only some requested countries have no data, a warning names them.
- A request gives up after 60 seconds, retries included. `eurodata.http.TIMEOUT = 180` waits longer.
  The ECB can take half a minute or more to answer a request it has not served recently.
- Messages about slow or retried requests come through the `eurodata` logger.
- `gdp` is seasonally and calendar adjusted, which suits comparing countries. National headlines
  often quote the unadjusted figure, so they can differ.
- The euro area for `unemployment`, `government debt` and `budget balance` is today's 21 members over
  the whole history (Eurostat `EA21`).
- ECB reference rates have no row for weekends. A holiday may have no row, or a `NaN` row flagged `H`.
- Every error raised by a source or lookup is a `eurodata.errors.EurodataError`. A badly formed
  argument is a `ValueError`, or a `TypeError` for the wrong type.

Replies are cached in `~/.cache/eurodata` for one day, so new figures can appear up to a day late.
`eurodata.clear_cache()` deletes them, `eurodata.http.CACHE_TTL = 0` turns the cache off and the
`EURODATA_CACHE_DIR` environment variable moves it.

## Add a source

1. Add `src/eurodata/sources/<id>.py` with `COUNTRIES` and `fetch(query)`, as described in
   `sources/base.py`.
2. Add it to the indicators it serves in `catalog.toml`.

Nothing else changes. See [CONTRIBUTING.md](https://github.com/astr0q/eurodata/blob/main/CONTRIBUTING.md).

## Data credits

- **Eurostat**, the statistical office of the European Union.
- **European Central Bank**, [ECB Data Portal](https://data.ecb.europa.eu).
- **Central Statistical Bureau of Latvia**, [Official Statistics Portal](https://stat.gov.lv).

This project is not affiliated with or endorsed by these institutions. The data stays theirs:
check their reuse terms and name the source when you publish it.

## License

The code is [MIT](https://github.com/astr0q/eurodata/blob/main/LICENSE) licensed. The licence does not cover the data.
