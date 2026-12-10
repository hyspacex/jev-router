"""`python -m logstat.cli FILE... [--json]` (FILE may be `-` for stdin)."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from typing import Iterator

from logstat.api import summarize
from logstat.parse import parse_lines
from logstat.top import render_top, slowest
from logstat.report import to_json, to_table


def read_lines(paths: list[str]) -> Iterator[str]:
    for path in paths:
        if path == "-":
            yield from sys.stdin
        else:
            with open(path, encoding="utf-8") as handle:
                yield from handle


def instant(text: str) -> datetime:
    """An ISO-8601 timestamp; one without an offset is UTC."""
    try:
        value = datetime.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not an ISO-8601 timestamp: {text!r}") from None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="logstat")
    parser.add_argument("files", nargs="+")
    parser.add_argument("--json", action="store_true", help="print JSON instead of a table")
    parser.add_argument("--top", type=int, default=0, metavar="N",
                        help="also list the N slowest requests")
    parser.add_argument("--percentile-method", choices=["linear", "nearest"], default="linear")
    parser.add_argument("--since", type=instant, help="keep requests at or after this time")
    parser.add_argument("--until", type=instant, help="keep requests before this time")
    args = parser.parse_args(argv)
    lines = list(read_lines(args.files))
    summary = summarize(lines, method=args.percentile_method, since=args.since, until=args.until)
    records = [r for r in parse_lines(lines)[0]
               if (args.since is None or r.ts >= args.since)
               and (args.until is None or r.ts < args.until)]
    top = slowest(records, args.top) if args.top > 0 else []
    if args.json:
        if args.top > 0:
            summary["slowest"] = top
        sys.stdout.write(to_json(summary))
    else:
        sys.stdout.write(to_table(summary) + render_top(top))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
