"""Parse access-log lines."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable

LINE = re.compile(
    r"^(?P<ts>\S+)\s+(?P<method>[A-Z]+)\s+(?P<path>/\S*)\s+(?P<status>\d{3})\s+(?P<ms>\d+)ms\s*$"
)


@dataclass(frozen=True)
class Record:
    ts: datetime  # always timezone-aware
    method: str
    path: str
    status: int
    ms: int

    @property
    def route(self) -> str:
        return f"{self.method} {self.path}"


def parse_line(line: str) -> Record | None:
    """A Record, or None when the line is malformed."""
    match = LINE.match(line.strip())
    if not match:
        return None
    try:
        ts = datetime.fromisoformat(match["ts"])
    except ValueError:
        return None
    if ts.tzinfo is None:
        return None
    path = match["path"].split("?", 1)[0]
    return Record(ts, match["method"], path, int(match["status"]), int(match["ms"]))


def parse_lines(lines: Iterable[str]) -> tuple[list[Record], int]:
    """(records, number of malformed lines). Blank lines are skipped silently."""
    records: list[Record] = []
    malformed = 0
    for line in lines:
        if not line.strip():
            continue
        record = parse_line(line)
        if record is None:
            malformed += 1
        else:
            records.append(record)
    return records, malformed
