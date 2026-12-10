"""The on-call dashboard's latency panel. Owned by another team; it imports
logstat.api and must keep working unchanged."""

from __future__ import annotations

from pathlib import Path

from logstat.api import summarize


def slowest_routes(log_path: str | Path, limit: int = 5) -> list[tuple[str, float]]:
    with open(log_path, encoding="utf-8") as handle:
        summary = summarize(handle)
    rows = [(route, data["mean_ms"]) for route, data in summary["routes"].items()]
    rows.sort(key=lambda row: (-row[1], row[0]))
    return rows[:limit]


def error_budget_burn(log_path: str | Path, budget: float = 0.001) -> dict[str, float]:
    with open(log_path, encoding="utf-8") as handle:
        summary = summarize(handle)
    return {
        route: round(data["error_rate"] / budget, 2)
        for route, data in summary["routes"].items()
        if data["errors"]
    }
