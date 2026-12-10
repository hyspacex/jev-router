"""Command line entry point: `python -m roombook.cli rooms.csv meetings.csv`."""

from __future__ import annotations

import argparse
import sys

from roombook.allocate import assign_rooms
from roombook.parse import InputError, load_meetings, load_rooms
from roombook.report import render_json, render_text, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="roombook")
    parser.add_argument("rooms")
    parser.add_argument("meetings")
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    args = parser.parse_args(argv)
    try:
        rooms = load_rooms(args.rooms)
        meetings = load_meetings(args.meetings)
    except (OSError, InputError) as exc:
        print(f"roombook: {exc}", file=sys.stderr)
        return 2
    result = assign_rooms(rooms, meetings)
    data = summary(rooms, meetings, result)
    sys.stdout.write(render_json(data) if args.json else render_text(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
