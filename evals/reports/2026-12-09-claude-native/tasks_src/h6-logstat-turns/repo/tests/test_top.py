from logstat.parse import parse_lines
from logstat.top import render_top, slowest

LINES = [
    "2026-11-02T10:15:03+01:00 GET /a 200 50ms",
    "2026-11-02T04:15:00-05:00 GET /b 200 90ms",
    "2026-11-02T09:15:01Z GET /c 500 90ms",
    "2026-11-02T09:15:02Z GET /d 200 10ms",
]


def test_slowest_ties_go_to_the_earlier_request():
    records, _ = parse_lines(LINES)
    rows = slowest(records, 3)
    assert [row["route"] for row in rows] == ["GET /b", "GET /c", "GET /a"]
    assert rows[0]["ts"] == "2026-11-02T09:15:00Z"


def test_render_top():
    records, _ = parse_lines(LINES)
    text = render_top(slowest(records, 1))
    assert "slowest requests:" in text and "GET /b" in text
    assert render_top([]) == ""
