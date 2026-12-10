import contextlib
import random
import signal

import pytest

from roombook.allocate import assign_rooms
from roombook.conflicts import count_conflicts, overlaps
from roombook.models import AllocationResult, Meeting, Room

LIMIT_SECONDS = 20


@contextlib.contextmanager
def deadline(seconds):
    def expired(signum, frame):
        raise TimeoutError(f"took longer than {seconds}s")

    previous = signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def reference_assign(rooms, meetings):
    """The documented rules, written out the slow way."""
    ordered = sorted(rooms, key=lambda r: r.number)
    busy_until = {r.number: None for r in ordered}
    result = AllocationResult()
    for m in sorted(meetings, key=lambda m: (m.start, m.id)):
        for room in ordered:
            end = busy_until[room.number]
            if (end is None or end <= m.start) and room.capacity >= m.size:
                busy_until[room.number] = m.end
                result.assignments[m.id] = room.number
                break
        else:
            result.rejected.append(m.id)
    return result


def reference_conflicts(meetings):
    count = 0
    for i in range(len(meetings)):
        for j in range(i + 1, len(meetings)):
            if overlaps(meetings[i], meetings[j]):
                count += 1
    return count


def sweep_conflicts(meetings):
    events = []
    for m in meetings:
        events.append((m.start, 1))
        events.append((m.end, 0))
    events.sort()
    running = total = 0
    for _, kind in events:
        if kind:
            total += running
            running += 1
        else:
            running -= 1
    return total


def random_case(rng, n_rooms, n_meetings, horizon, max_cap):
    numbers = rng.sample(range(1, n_rooms * 5), n_rooms)
    rooms = [Room(number, rng.randint(1, max_cap)) for number in numbers]
    meetings = []
    for i in range(n_meetings):
        start = rng.randrange(horizon)
        meetings.append(Meeting(f"m{rng.randrange(10 ** 6)}-{i}", start,
                                start + rng.randint(1, horizon // 4 + 1),
                                rng.randint(1, max_cap)))
    rng.shuffle(meetings)
    return rooms, meetings


# --- the documented rules ---------------------------------------------------

def test_lowest_number_not_best_fit():
    rooms = [Room(9, 3), Room(4, 50), Room(7, 6)]
    result = assign_rooms(rooms, [Meeting("a", 0, 10, 3)])
    assert result.assignments == {"a": 4}


def test_unsorted_room_numbers_and_reuse_at_boundary():
    rooms = [Room(300, 8), Room(12, 8), Room(150, 8)]
    meetings = [
        Meeting("x", 0, 30, 2),
        Meeting("y", 10, 30, 2),
        Meeting("z", 30, 40, 2),
        Meeting("w", 30, 40, 2),
    ]
    result = assign_rooms(rooms, meetings)
    assert result.assignments == {"x": 12, "y": 150, "w": 12, "z": 150}
    assert result.rejected == []


def test_same_start_is_ordered_by_id_as_strings():
    rooms = [Room(1, 5), Room(2, 5)]
    meetings = [Meeting("m9", 0, 10, 1), Meeting("m10", 0, 10, 1), Meeting("m11", 0, 5, 1)]
    result = assign_rooms(rooms, meetings)
    assert result.assignments == {"m10": 1, "m11": 2}
    assert result.rejected == ["m9"]


def test_rejected_meeting_frees_nothing_and_order_is_kept():
    rooms = [Room(1, 2)]
    meetings = [
        Meeting("b", 5, 50, 9),
        Meeting("a", 0, 100, 2),
        Meeting("c", 6, 7, 1),
        Meeting("d", 100, 101, 1),
    ]
    result = assign_rooms(rooms, meetings)
    assert result.assignments == {"a": 1, "d": 1}
    assert result.rejected == ["b", "c"]


def test_inputs_are_not_modified():
    rooms = [Room(2, 4), Room(1, 4)]
    meetings = [Meeting("b", 5, 9, 1), Meeting("a", 0, 9, 1)]
    rooms_before, meetings_before = list(rooms), list(meetings)
    assign_rooms(rooms, meetings)
    assert rooms == rooms_before and meetings == meetings_before


def test_empty_inputs():
    assert assign_rooms([], [Meeting("a", 0, 1, 1)]).rejected == ["a"]
    empty = assign_rooms([Room(1, 1)], [])
    assert empty.assignments == {} and empty.rejected == []
    assert count_conflicts([]) == 0
    assert count_conflicts([Meeting("a", 0, 1, 1)]) == 0


@pytest.mark.parametrize("seed", range(40))
def test_matches_the_rules_on_random_buildings(seed):
    rng = random.Random(seed)
    rooms, meetings = random_case(rng, rng.randint(1, 30), rng.randint(0, 120),
                                  horizon=rng.choice([20, 200, 2000]), max_cap=rng.choice([3, 12, 60]))
    got = assign_rooms(rooms, meetings)
    want = reference_assign(rooms, meetings)
    assert got.assignments == want.assignments
    assert got.rejected == want.rejected


@pytest.mark.parametrize("seed", range(20))
def test_conflicts_match_on_random_sets(seed):
    rng = random.Random(1000 + seed)
    _, meetings = random_case(rng, 1, rng.randint(0, 150), horizon=rng.choice([10, 100, 1000]),
                              max_cap=3)
    # identical and touching intervals on purpose
    meetings += [Meeting("dup1", 5, 9, 1), Meeting("dup2", 5, 9, 1), Meeting("t", 9, 12, 1)]
    assert count_conflicts(meetings) == reference_conflicts(meetings)


def test_medium_building_matches_the_rules():
    rng = random.Random(99)
    rooms, meetings = random_case(rng, 600, 2500, horizon=5000, max_cap=40)
    got = assign_rooms(rooms, meetings)
    want = reference_assign(rooms, meetings)
    assert got.assignments == want.assignments
    assert got.rejected == want.rejected


# --- scale ------------------------------------------------------------------

def adversarial_quarter():
    """40,000 rooms: the lowest-numbered 25,000 are small, the rest large with
    capacities that are almost all different. Most meetings need a large room."""
    rng = random.Random(2026)
    n_small, n_large = 25_000, 15_000
    numbers = list(range(1000, 1000 + n_small + n_large))
    rooms = [Room(numbers[i], rng.randint(1, 9)) for i in range(n_small)]
    rooms += [Room(numbers[n_small + i], rng.randint(10, 1_000_000)) for i in range(n_large)]
    rng.shuffle(rooms)
    meetings = []
    for i in range(100_000):
        start = rng.randrange(0, 130_000)
        length = rng.randint(15, 600)
        size = rng.randint(1, 9) if rng.random() < 0.3 else rng.randint(10, 50_000)
        meetings.append(Meeting(f"q{i}", start, start + length, size))
    return rooms, meetings


def check_consistent(rooms, meetings, result):
    by_number = {room.number: room for room in rooms}
    by_id = {m.id: m for m in meetings}
    assert len(result.assignments) + len(result.rejected) == len(meetings)
    per_room = {}
    for meeting_id, number in result.assignments.items():
        meeting = by_id[meeting_id]
        assert by_number[number].capacity >= meeting.size
        per_room.setdefault(number, []).append((meeting.start, meeting.end))
    for spans in per_room.values():
        spans.sort()
        for (_, end), (start, _) in zip(spans, spans[1:]):
            assert end <= start


def test_quarter_scale_allocation():
    rooms, meetings = adversarial_quarter()
    with deadline(LIMIT_SECONDS):
        result = assign_rooms(rooms, meetings)
    check_consistent(rooms, meetings, result)
    # A few decisions that follow directly from the rules.
    first = min(meetings, key=lambda m: (m.start, m.id))
    eligible = [r.number for r in rooms if r.capacity >= first.size]
    assert result.assignments[first.id] == min(eligible)
    assert len(result.assignments) > 90_000


def test_quarter_scale_conflicts():
    rng = random.Random(7)
    meetings = []
    for i in range(200_000):
        start = rng.randrange(0, 500_000)
        meetings.append(Meeting(f"c{i}", start, start + rng.choice([15, 30, 60, 90, 120]), 1))
    meetings += [Meeting("edge-a", 1000, 1030, 1), Meeting("edge-b", 1030, 1060, 1)]
    with deadline(LIMIT_SECONDS):
        got = count_conflicts(meetings)
    assert got == sweep_conflicts(meetings)
