"""Aggregate records per route."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable

from logstat.parse import Record


@dataclass
class RouteStats:
    count: int = 0
    errors: int = 0
    durations: list[int] = field(default_factory=list)

    def add(self, record: Record) -> None:
        self.count += 1
        if record.status >= 500:
            self.errors += 1
        self.durations.append(record.ms)

    @property
    def mean_ms(self) -> float:
        return sum(self.durations) / self.count if self.count else 0.0

    @property
    def error_rate(self) -> float:
        return self.errors / self.count if self.count else 0.0


METHODS = ("nearest", "linear")


def percentile(values: list[int], p: float, method: str = "nearest") -> float:
    """The `p`th percentile of `values` (non-empty).

    nearest: the smallest value with at least p% of the values <= it.
    linear: interpolate at position (n - 1) * p / 100 of the sorted values.
    """
    if method not in METHODS:
        raise ValueError(f"unknown percentile method {method!r}")
    ordered = sorted(values)
    n = len(ordered)
    if method == "nearest":
        rank = max(1, math.ceil(p * n / 100))
        return ordered[rank - 1]
    position = (n - 1) * p / 100
    low = math.floor(position)
    high = min(low + 1, n - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def aggregate(records: Iterable[Record]) -> dict[str, RouteStats]:
    routes: dict[str, RouteStats] = {}
    for record in records:
        routes.setdefault(record.route, RouteStats()).add(record)
    return routes
