"""Write a synthetic quarter of rooms and meetings, for trying the allocator at scale.

    python tools/gen_quarter.py --rooms 40000 --meetings 100000 out/
"""

from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path

QUARTER_MINUTES = 13 * 7 * 24 * 60


def generate(rooms: int, meetings: int, seed: int) -> tuple[list[tuple], list[tuple]]:
    rng = random.Random(seed)
    numbers = rng.sample(range(100, 100 + rooms * 3), rooms)
    room_rows = [(number, rng.choice([2, 4, 4, 6, 8, 8, 12, 20, 40, 120])) for number in numbers]
    meeting_rows = []
    for index in range(meetings):
        start = rng.randrange(0, QUARTER_MINUTES - 240)
        length = rng.choice([15, 30, 30, 45, 60, 60, 90, 120, 240])
        size = rng.choice([1, 2, 2, 3, 4, 5, 6, 8, 10, 15, 30, 80])
        meeting_rows.append((f"m{index}", start, start + length, size))
    return room_rows, meeting_rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rooms", type=int, default=40000)
    parser.add_argument("--meetings", type=int, default=100000)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    room_rows, meeting_rows = generate(args.rooms, args.meetings, args.seed)
    with open(args.out / "rooms.csv", "w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["number", "capacity"])
        writer.writerows(room_rows)
    with open(args.out / "meetings.csv", "w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["id", "start", "end", "size"])
        writer.writerows(meeting_rows)


if __name__ == "__main__":
    main()
