"""Assign meetings to rooms."""

from __future__ import annotations

from typing import Sequence

from roombook.models import AllocationResult, Meeting, Room


def assign_rooms(rooms: Sequence[Room], meetings: Sequence[Meeting]) -> AllocationResult:
    """Give each meeting a room, or reject it.

    The rules, which the facilities team depends on:

    1. Meetings are considered one at a time in order of `start`, and meetings
       that start at the same minute in order of `id` (plain string order, so
       "m10" comes before "m9"). The input order does not matter.
    2. When a meeting is considered, every room whose current meeting has
       ended at or before the new meeting's `start` is free again. Intervals
       are half-open, so a room freed at 600 can take a meeting starting at 600.
    3. The meeting goes to the free room with the **lowest room number** among
       those whose capacity is at least the meeting's `size`. Not the smallest
       room that fits, not the first one in the export: the lowest number.
    4. If no free room is big enough, the meeting is rejected. It does not
       wait and it does not displace anyone; it is appended to `rejected`.
    5. A rejected meeting never occupies a room, so it frees nothing later.

    Rooms and meetings are not modified.
    """
    ordered_rooms = sorted(rooms, key=lambda room: room.number)
    busy_until: dict[int, int | None] = {room.number: None for room in ordered_rooms}
    result = AllocationResult()

    for meeting in sorted(meetings, key=lambda m: (m.start, m.id)):
        chosen: Room | None = None
        for room in ordered_rooms:
            end = busy_until[room.number]
            if end is not None and end > meeting.start:
                continue
            if room.capacity < meeting.size:
                continue
            chosen = room
            break
        if chosen is None:
            result.rejected.append(meeting.id)
            continue
        busy_until[chosen.number] = meeting.end
        result.assignments[meeting.id] = chosen.number

    return result


def rejection_rate(result: AllocationResult) -> float:
    total = len(result.assignments) + len(result.rejected)
    return len(result.rejected) / total if total else 0.0
