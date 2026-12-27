# Contributing

## Set up

```sh
python -m venv .venv
.venv/Scripts/activate        # Linux and macOS: source .venv/bin/activate
pip install -e .[dev]
ruff check .
ruff format .
pytest                        # offline, on saved replies
pytest -m live                # optional, calls the real APIs
```

## Rules

- **Never write a dataset id or series key from memory.** Check it against the live API first.
  Classifications change and old datasets freeze without warning.
- Use only publicly available data.
- Never fill, interpolate or invent values.
- Keep series that measure different things apart. National CPI is not HICP.
- Tests run offline. Save a small real reply in `tests/fixtures/`; if you edit it to cover a
  case, say so in the test.

## Add an indicator

Add a table to `src/eurodata/catalog.toml`: a title, aliases and one `[[name.sources]]` block per
source, in priority order. The first source that covers all requested countries is used.

| Key | Meaning |
|---|---|
| `default_country` | used when the caller gives none |
| `needs_currency` | the caller must pass `currency=` |
| `id`, `dataset`, `unit`, `frequency` | required in each source block |
| `filters` | Eurostat and Latvia: dimension codes that leave one series per country |
| `key` | ECB: the series key |
| `geo` | Eurostat: area codes this dataset names differently |

Eurostat handles monthly, quarterly and annual data, Latvia monthly only.

## Add a source

`src/eurodata/sources/<id>.py` needs two names:

```python
COUNTRIES: frozenset[str]                   # areas it can serve

def fetch(query: Query) -> pd.DataFrame     # return schema.standardize(your_table)
```

Fetch with `eurodata.http.get_json` or `get_text`, which handle the time limit, retries and cache.
Respect the source's rate limits, as `latvia.py` does. Raise `NoDataError` when there is nothing to
return. Then add the source to `catalog.toml`, save a reply and write a test.
