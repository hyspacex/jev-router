"""`python -m logstat.cli FILE... [--json]` (FILE may be `-` for stdin)."""

from __future__ import annotations

import argparse
import sys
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="logstat")
    parser.add_argument("files", nargs="+")
    parser.add_argument("--json", action="store_true", help="print JSON instead of a table")
    parser.add_argument("--top", type=int, default=0, metavar="N",
                        help="also list the N slowest requests")
    args = parser.parse_args(argv)
    lines = list(read_lines(args.files))
    summary = summarize(lines)
    top = slowest(parse_lines(lines)[0], args.top) if args.top > 0 else []
    if args.json:
        if args.top > 0:
            summary["slowest"] = top
        sys.stdout.write(to_json(summary))
    else:
        sys.stdout.write(to_table(summary) + render_top(top))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
