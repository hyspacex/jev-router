from roombook.allocate import assign_rooms, rejection_rate
from roombook.models import Meeting, Room


def test_lowest_numbered_room_that_fits():
    rooms = [Room(30, 10), Room(10, 2), Room(20, 6)]
    meetings = [Meeting("a", 0, 60, 5)]
    result = assign_rooms(rooms, meetings)
    assert result.assignments == {"a": 20}


def test_room_freed_at_start_is_reused():
    rooms = [Room(1, 4), Room(2, 4)]
    meetings = [Meeting("a", 0, 30, 2), Meeting("b", 30, 60, 2)]
    result = assign_rooms(rooms, meetings)
    assert result.assignments == {"a": 1, "b": 1}


def test_rejected_when_nothing_fits():
    rooms = [Room(1, 4)]
    meetings = [Meeting("a", 0, 30, 2), Meeting("b", 10, 20, 2), Meeting("c", 40, 50, 9)]
    result = assign_rooms(rooms, meetings)
    assert result.assignments == {"a": 1}
    assert result.rejected == ["b", "c"]
    assert rejection_rate(result) == 2 / 3
