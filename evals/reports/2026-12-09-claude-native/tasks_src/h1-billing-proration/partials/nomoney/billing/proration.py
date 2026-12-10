"""Partial-period charges and credits."""

from __future__ import annotations

from datetime import date

from billing.money import div_round
from billing.periods import Period


def days_used(start: date, end: date) -> int:
    # From `start` inclusive to `end` exclusive (README.md, Proration).
    return (end - start).days


def prorate(monthly_cents: int, period: Period, start: date, end: date) -> int:
    """The part of `monthly_cents` that covers `start`..`end` within `period`."""
    if not (period.start <= start <= end <= period.end):
        raise ValueError(f"{start}..{end} is not inside {period}")
    return div_round(monthly_cents * days_used(start, end), period.days)
