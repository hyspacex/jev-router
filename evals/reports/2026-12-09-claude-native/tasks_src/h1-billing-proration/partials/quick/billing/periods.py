"""Monthly billing periods anchored on a day of the month."""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date


def add_months(day: date, months: int) -> date:
    """The same day of the month `months` later, clamped to the month's end."""
    month_index = day.month - 1 + months
    year = day.year + month_index // 12
    month = month_index % 12 + 1
    last = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, last))


@dataclass(frozen=True)
class Period:
    start: date
    end: date  # exclusive

    @property
    def days(self) -> int:
        return (self.end - self.start).days

    def __contains__(self, day: date) -> bool:
        return self.start <= day < self.end


def period_containing(anchor: date, day: date) -> Period:
    """The billing period of a subscription anchored at `anchor` that holds `day`."""
    if day < anchor:
        raise ValueError(f"{day} is before the anchor date {anchor}")
    # Every start is computed from the anchor itself (README.md), so a
    # clamped short month does not drag later periods earlier.
    months = (day.year - anchor.year) * 12 + (day.month - anchor.month)
    k = max(months - 1, 0)
    while add_months(anchor, k + 1) <= day:
        k += 1
    while k > 0 and add_months(anchor, k) > day:
        k -= 1
    return Period(add_months(anchor, k), add_months(anchor, k + 1))


def periods_between(anchor: date, first: date, last: date) -> list[Period]:
    """Every period that overlaps the days from `first` to `last` inclusive."""
    periods = [period_containing(anchor, first)]
    while periods[-1].end <= last:
        periods.append(period_containing(anchor, periods[-1].end))
    return periods
