from roombook.conflicts import count_conflicts, overlaps, peak_concurrency
from roombook.models import Meeting


def test_touching_meetings_do_not_overlap():
    assert not overlaps(Meeting("a", 0, 30, 1), Meeting("b", 30, 60, 1))


def test_count_conflicts_small():
    meetings = [
        Meeting("a", 0, 60, 1),
        Meeting("b", 30, 90, 1),
        Meeting("c", 60, 120, 1),
        Meeting("d", 0, 60, 1),
    ]
    # a-b, a-d, b-c, b-d
    assert count_conflicts(meetings) == 4


def test_peak_concurrency():
    meetings = [Meeting("a", 0, 60, 1), Meeting("b", 30, 90, 1), Meeting("c", 60, 120, 1)]
    assert peak_concurrency(meetings) == 2
