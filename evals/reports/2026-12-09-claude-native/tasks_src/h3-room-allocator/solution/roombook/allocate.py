"""Assign meetings to rooms."""

from __future__ import annotations

import heapq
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

    Implementation: rooms are indexed in room-number order and a max segment
    tree holds the capacity of each free room (-1 when busy). The leftmost
    leaf with capacity >= size is the lowest-numbered free room that fits,
    found in O(log rooms). Busy rooms sit in a heap keyed by end time.
    """
    ordered_rooms = sorted(rooms, key=lambda room: room.number)
    free = _FreeRooms([room.capacity for room in ordered_rooms])
    busy: list[tuple[int, int]] = []  # (end, room index)
    result = AllocationResult()

    for meeting in sorted(meetings, key=lambda m: (m.start, m.id)):
        while busy and busy[0][0] <= meeting.start:
            _, index = heapq.heappop(busy)
            free.give_back(index, ordered_rooms[index].capacity)
        index = free.leftmost_at_least(meeting.size)
        if index < 0:
            result.rejected.append(meeting.id)
            continue
        free.take(index)
        heapq.heappush(busy, (meeting.end, index))
        result.assignments[meeting.id] = ordered_rooms[index].number

    return result


class _FreeRooms:
    """Max segment tree over room capacities; busy rooms hold -1."""

    def __init__(self, capacities: list[int]) -> None:
        size = 1
        while size < max(1, len(capacities)):
            size *= 2
        self.size = size
        tree = [-1] * (2 * size)
        tree[size:size + len(capacities)] = capacities
        for node in range(size - 1, 0, -1):
            left, right = tree[2 * node], tree[2 * node + 1]
            tree[node] = left if left >= right else right
        self.tree = tree

    def _set(self, index: int, value: int) -> None:
        tree = self.tree
        node = index + self.size
        tree[node] = value
        node //= 2
        while node:
            left, right = tree[2 * node], tree[2 * node + 1]
            tree[node] = left if left >= right else right
            node //= 2

    def take(self, index: int) -> None:
        self._set(index, -1)

    def give_back(self, index: int, capacity: int) -> None:
        self._set(index, capacity)

    def leftmost_at_least(self, need: int) -> int:
        tree = self.tree
        if tree[1] < need:
            return -1
        node = 1
        size = self.size
        while node < size:
            node *= 2
            if tree[node] < need:
                node += 1
        return node - size


def rejection_rate(result: AllocationResult) -> float:
    total = len(result.assignments) + len(result.rejected)
    return len(result.rejected) / total if total else 0.0
