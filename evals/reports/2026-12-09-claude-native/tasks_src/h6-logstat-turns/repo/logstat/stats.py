"""Aggregate records per route."""

from __future__ import annotations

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


def aggregate(records: Iterable[Record]) -> dict[str, RouteStats]:
    routes: dict[str, RouteStats] = {}
    for record in records:
        routes.setdefault(record.route, RouteStats()).add(record)
    return routes
