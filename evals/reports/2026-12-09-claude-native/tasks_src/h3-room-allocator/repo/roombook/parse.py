"""Load rooms and meetings from the booking system's CSV export."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable

from roombook.models import Meeting, Room


class InputError(ValueError):
    """A row in the export breaks one of the documented rules."""


def _int(value: str, what: str, line: int) -> int:
    try:
        return int(value.strip())
    except ValueError:
        raise InputError(f"line {line}: {what} {value!r} is not an integer") from None


def parse_rooms(rows: Iterable[dict[str, str]]) -> list[Room]:
    rooms: list[Room] = []
    seen: set[int] = set()
    for line, row in enumerate(rows, start=2):
        number = _int(row["number"], "room number", line)
        capacity = _int(row["capacity"], "capacity", line)
        if number in seen:
            raise InputError(f"line {line}: room {number} listed twice")
        if capacity < 1:
            raise InputError(f"line {line}: room {number} has capacity {capacity}")
        seen.add(number)
        rooms.append(Room(number, capacity))
    return rooms


def parse_meetings(rows: Iterable[dict[str, str]]) -> list[Meeting]:
    meetings: list[Meeting] = []
    seen: set[str] = set()
    for line, row in enumerate(rows, start=2):
        meeting_id = row["id"].strip()
        if not meeting_id:
            raise InputError(f"line {line}: empty meeting id")
        if meeting_id in seen:
            raise InputError(f"line {line}: meeting {meeting_id} listed twice")
        start = _int(row["start"], "start", line)
        end = _int(row["end"], "end", line)
        size = _int(row["size"], "size", line)
        if end <= start:
            raise InputError(f"line {line}: meeting {meeting_id} ends before it starts")
        if size < 1:
            raise InputError(f"line {line}: meeting {meeting_id} has size {size}")
        seen.add(meeting_id)
        meetings.append(Meeting(meeting_id, start, end, size))
    return meetings


def load_rooms(path: str | Path) -> list[Room]:
    with open(path, newline="") as handle:
        return parse_rooms(csv.DictReader(handle))


def load_meetings(path: str | Path) -> list[Meeting]:
    with open(path, newline="") as handle:
        return parse_meetings(csv.DictReader(handle))
