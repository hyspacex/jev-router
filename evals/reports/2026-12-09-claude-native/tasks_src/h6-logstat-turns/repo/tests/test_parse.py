from datetime import timedelta, timezone

from logstat.parse import parse_line, parse_lines


def test_parse_line():
    record = parse_line("2026-11-02T10:15:03+01:00 GET /api/users/42?expand=1 200 123ms")
    assert record.method == "GET"
    assert record.path == "/api/users/42"
    assert record.status == 200 and record.ms == 123
    assert record.ts.utcoffset() == timedelta(hours=1)


def test_z_suffix_is_utc():
    record = parse_line("2026-11-02T09:15:04Z GET /x 200 1ms")
    assert record.ts.tzinfo is not None
    assert record.ts.utcoffset() == timezone.utc.utcoffset(None)


def test_malformed_and_blank_lines():
    records, malformed = parse_lines(["", "garbage\n", "2026-11-02T09:15:04 GET /x 200 1ms\n",
                                      "2026-11-02T09:15:04Z GET /x 200 1ms\n"])
    assert len(records) == 1
    assert malformed == 2
