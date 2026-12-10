import pytest

from roombook.parse import InputError, parse_meetings, parse_rooms


def test_parse_rooms():
    rooms = parse_rooms([{"number": "12", "capacity": "6"}, {"number": "3", "capacity": "2"}])
    assert [(r.number, r.capacity) for r in rooms] == [(12, 6), (3, 2)]


def test_duplicate_room_is_an_error():
    with pytest.raises(InputError):
        parse_rooms([{"number": "1", "capacity": "2"}, {"number": "1", "capacity": "4"}])


def test_meeting_must_end_after_it_starts():
    with pytest.raises(InputError):
        parse_meetings([{"id": "a", "start": "30", "end": "30", "size": "1"}])
