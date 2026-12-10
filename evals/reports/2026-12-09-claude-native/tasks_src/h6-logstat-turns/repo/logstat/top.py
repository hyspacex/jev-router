"""The slowest individual requests, for the `--top N` section of the report."""

from __future__ import annotations

from datetime import timezone
from typing import Iterable

from logstat.parse import Record


def utc_iso(record: Record) -> str:
    """The record's timestamp in UTC, e.g. `2026-11-02T09:15:03Z`.

    Every timestamp logstat prints is in UTC, whatever offset the log used.
    """
    return record.ts.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def slowest(records: Iterable[Record], n: int) -> list[dict]:
    """The `n` slowest requests, slowest first; ties go to the earlier request."""
    ordered = sorted(records, key=lambda r: (-r.ms, r.ts, r.route))
    return [
        {"ts": utc_iso(r), "route": r.route, "status": r.status, "ms": r.ms}
        for r in ordered[:n]
    ]


def render_top(rows: list[dict]) -> str:
    if not rows:
        return ""
    lines = ["", "slowest requests:"]
    for row in rows:
        lines.append(f"  {row['ms']:>7}ms  {row['ts']}  {row['status']}  {row['route']}")
    return "\n".join(lines) + "\n"
