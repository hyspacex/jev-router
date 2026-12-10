"""The library entry point. Imported by dashboard/panel.py and other jobs."""

from __future__ import annotations

from datetime import datetime
from typing import Iterable

from logstat.parse import parse_lines
from logstat.stats import METHODS, RouteStats, aggregate, percentile


def route_summary(stats: RouteStats, method: str = "nearest") -> dict:
    return {
        "count": stats.count,
        "errors": stats.errors,
        "error_rate": round(stats.error_rate, 4),
        "mean_ms": round(stats.mean_ms, 1),
        "p50_ms": round(percentile(stats.durations, 50, method), 1),
        "p95_ms": round(percentile(stats.durations, 95, method), 1),
    }


def summarize(lines: Iterable[str], *, method: str = "nearest",
              since: datetime | None = None, until: datetime | None = None) -> dict:
    """Summarise log lines; see README.md for the shape of the result.

    `method` is the percentile method ("nearest" or "linear"). `since` and
    `until` (timezone-aware) keep records with since <= ts < until;
    `malformed` still counts every malformed line.
    """
    if method not in METHODS:
        raise ValueError(f"unknown percentile method {method!r}")
    records, malformed = parse_lines(lines)
    if since is not None:
        records = [r for r in records if r.ts >= since]
    if until is not None:
        records = [r for r in records if r.ts < until]
    routes = aggregate(records)
    return {
        "total": len(records),
        "malformed": malformed,
        "routes": {route: route_summary(stats, method) for route, stats in routes.items()},
    }
