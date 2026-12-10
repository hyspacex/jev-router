"""Human and machine summaries of an allocation."""

from __future__ import annotations

import json
from typing import Sequence

from roombook.allocate import rejection_rate
from roombook.conflicts import count_conflicts, peak_concurrency
from roombook.models import AllocationResult, Meeting, Room


def summary(rooms: Sequence[Room], meetings: Sequence[Meeting],
            result: AllocationResult) -> dict:
    per_room = result.meetings_per_room()
    busiest = sorted(per_room.items(), key=lambda item: (-item[1], item[0]))[:5]
    return {
        "rooms": len(rooms),
        "meetings": len(meetings),
        "assigned": len(result.assignments),
        "rejected": len(result.rejected),
        "rejection_rate": round(rejection_rate(result), 4),
        "conflicting_pairs": count_conflicts(meetings),
        "peak_concurrency": peak_concurrency(meetings),
        "busiest_rooms": [{"room": room, "meetings": n} for room, n in busiest],
        "first_rejected": result.rejected[:10],
    }


def render_text(data: dict) -> str:
    lines = [
        f"rooms              {data['rooms']}",
        f"meetings           {data['meetings']}",
        f"assigned           {data['assigned']}",
        f"rejected           {data['rejected']} ({data['rejection_rate']:.2%})",
        f"conflicting pairs  {data['conflicting_pairs']}",
        f"peak concurrency   {data['peak_concurrency']}",
        "busiest rooms:",
    ]
    for entry in data["busiest_rooms"]:
        lines.append(f"  room {entry['room']:>6}  {entry['meetings']} meetings")
    if data["first_rejected"]:
        lines.append("first rejected: " + ", ".join(data["first_rejected"]))
    return "\n".join(lines) + "\n"


def render_json(data: dict) -> str:
    return json.dumps(data, indent=2, sort_keys=True) + "\n"
