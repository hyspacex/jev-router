"""The library entry point. Imported by dashboard/panel.py and other jobs."""

from __future__ import annotations

from typing import Iterable

from logstat.parse import parse_lines
from logstat.stats import RouteStats, aggregate


def route_summary(stats: RouteStats) -> dict:
    return {
        "count": stats.count,
        "errors": stats.errors,
        "error_rate": round(stats.error_rate, 4),
        "mean_ms": round(stats.mean_ms, 1),
    }


def summarize(lines: Iterable[str]) -> dict:
    """Summarise log lines; see README.md for the shape of the result."""
    records, malformed = parse_lines(lines)
    routes = aggregate(records)
    return {
        "total": len(records),
        "malformed": malformed,
        "routes": {route: route_summary(stats) for route, stats in routes.items()},
    }
