"""Overlap statistics over a set of meetings, regardless of rooms."""

from __future__ import annotations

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
    count = 0
    for i in range(len(meetings)):
        for j in range(i + 1, len(meetings)):
            if overlaps(meetings[i], meetings[j]):
                count += 1
    return count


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
