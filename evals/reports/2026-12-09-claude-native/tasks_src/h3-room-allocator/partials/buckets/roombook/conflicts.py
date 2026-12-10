"""Overlap statistics over a set of meetings, regardless of rooms."""

from __future__ import annotations

from bisect import bisect_right
from typing import Sequence

from roombook.models import Meeting


def overlaps(a: Meeting, b: Meeting) -> bool:
    """Whether two meetings share at least one minute.

    Intervals are half-open: [0, 30) and [30, 60) do not overlap.
    """
    return a.start < b.end and b.start < a.end


def count_conflicts(meetings: Sequence[Meeting]) -> int:
    """The number of unordered pairs of distinct meetings that overlap.

    Two meetings with identical times count as one overlapping pair; a meeting
    is never paired with itself.
    """
    # Every duration is positive, so in a non-overlapping pair exactly one
    # meeting ends at or before the other starts. Count those pairs and take
    # them away from all pairs.
    n = len(meetings)
    ends = sorted(meeting.end for meeting in meetings)
    apart = sum(bisect_right(ends, meeting.start) for meeting in meetings)
    return n * (n - 1) // 2 - apart


def peak_concurrency(meetings: Sequence[Meeting]) -> int:
    """The largest number of meetings running at the same minute."""
    events: list[tuple[int, int]] = []
    for meeting in meetings:
        events.append((meeting.start, 1))
        events.append((meeting.end, -1))
    # An end and a start at the same minute do not overlap, so ends go first.
    events.sort(key=lambda event: (event[0], event[1]))
    running = peak = 0
    for _, delta in events:
        running += delta
        peak = max(peak, running)
    return peak
