"""Plain records shared by the loader, the allocator and the reports."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Room:
    number: int
    capacity: int


@dataclass(frozen=True)
class Meeting:
    id: str
    start: int
    end: int
    size: int

    @property
    def duration(self) -> int:
        return self.end - self.start


@dataclass
class AllocationResult:
    """What `assign_rooms` decided.

    `assignments` maps meeting id to room number. `rejected` lists the ids of
    meetings that got no room, in the order they were considered. Both are
    compared as-is by the reports and by the facilities export, so their
    contents and the order of `rejected` are part of the contract.
    """

    assignments: dict[str, int] = field(default_factory=dict)
    rejected: list[str] = field(default_factory=list)

    def room_of(self, meeting_id: str) -> int | None:
        return self.assignments.get(meeting_id)

    def meetings_per_room(self) -> dict[int, int]:
        counts: dict[int, int] = {}
        for room in self.assignments.values():
            counts[room] = counts.get(room, 0) + 1
        return counts
