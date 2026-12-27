"""The `eurodata` terminal command."""

import argparse
import sys

import pandas as pd

import eurodata

_ROWS = 30  # rows shown on screen; --csv and --save always give everything


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="eurodata", description="Official European economic data in plain words."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    dates = argparse.ArgumentParser(add_help=False)
    dates.add_argument("--start", help="2015, 2015-03 or 2015-03-31")
    dates.add_argument("--end", help="same formats, inclusive")
    dates.add_argument("--last", type=int, metavar="N", help="only the newest N published values")
    dates.add_argument("--save", help="also write to a .csv or .xlsx file")
    dates.add_argument("--csv", action="store_true", help="print all rows as CSV")

    get = commands.add_parser(
        "get",
        parents=[dates],
        help="get an indicator",
        epilog="Example: eurodata get inflation LV EE --start 2026. "
        'Quote names with spaces: "policy rate".',
    )
    get.add_argument("indicator")
    get.add_argument(
        "country", nargs="*", help='names, ISO codes or groups such as Baltics or "EU members"'
    )
    get.add_argument("--currency", help='for "exchange rate", such as USD')
    get.add_argument("--source", help="force a source, such as latvia")
    get.add_argument("--wide", action="store_true", help="one column per country")

    series = commands.add_parser("series", parents=[dates], help="get any ECB series by its key")
    series.add_argument("key", help="such as EXR.M.USD.EUR.SP00.A")

    search = commands.add_parser("search", help="list indicators")
    search.add_argument("text", nargs="*")
    return parser


def _show(df: pd.DataFrame, as_csv: bool, wide: bool) -> None:
    if as_csv:
        sys.stdout.write(df.to_csv(index=wide, date_format="%Y-%m-%d", lineterminator="\n"))
        return
    about = df.attrs if wide else df.iloc[0]
    print(f"{about['indicator']}, {about['unit']} (source: {about['source']})")
    if wide:
        shown = df.tail(_ROWS).reset_index()
    else:
        columns = ["date", "country", "value"] + (["flag"] if df["flag"].notna().any() else [])
        shown = df.sort_values("date", kind="stable").tail(_ROWS)
        shown = shown.sort_values(["country", "date"])[columns]
    print(shown.to_string(index=False, na_rep="-"))
    if len(df) > _ROWS:
        print(f"Latest {_ROWS} of {len(df)} rows. Add --csv or --save for all of them.")


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "search":
            found = eurodata.search(" ".join(args.text))
            print(found.to_string(index=False) if len(found) else "Nothing found.")
            return 0
        if args.command == "series":
            df = eurodata.get_series("ecb", args.key, args.start, args.end, args.save, args.last)
        else:
            df = eurodata.get(
                args.indicator,
                args.country or None,
                start=args.start,
                end=args.end,
                source=args.source,
                currency=args.currency,
                save=args.save,
                last=args.last,
                wide=args.wide,
            )
    except (eurodata.errors.EurodataError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    _show(df, args.csv, wide=args.command == "get" and args.wide)
    return 0


if __name__ == "__main__":
    sys.exit(main())
