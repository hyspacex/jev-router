import json
import os
import random
import time
from pathlib import Path

import pytest

from dashboard.panel import error_budget_burn, slowest_routes
from logstat.api import summarize
from logstat.cli import main

SAMPLE = Path(__file__).resolve().parent.parent / "samples" / "gateway.log"


def line(ts, method, path, status, ms):
    return f"{ts} {method} {path} {status} {ms}ms\n"


def percentile_lines():
    rng = random.Random(5)
    rows = []
    for ms in range(10, 201, 10):                     # 20 values: 10..200
        rows.append(("GET", "/a", 200, ms))
    for ms in (5, 1, 9, 3, 7, 11, 2):                 # 7 values
        rows.append(("POST", "/b", 200, ms))
    rows.append(("GET", "/c", 503, 42))               # 1 value
    for ms in (400, 100, 300, 200):                   # 4 values
        rows.append(("PUT", "/d", 200, ms))
    rng.shuffle(rows)
    lines = [line("2026-11-02T10:00:00Z", m, p, s, ms) for m, p, s, ms in rows]
    lines.insert(3, "garbage\n")
    return lines


NEAREST = {
    "GET /a": (100, 190),
    "POST /b": (5, 11),
    "GET /c": (42, 42),
    "PUT /d": (200, 400),
}
LINEAR = {
    "GET /a": (105.0, 190.5),
    "POST /b": (5.0, 10.4),
    "GET /c": (42.0, 42.0),
    "PUT /d": (250.0, 385.0),
}


def percentiles(summary):
    return {route: (row["p50_ms"], row["p95_ms"]) for route, row in summary["routes"].items()}


def test_api_defaults_to_nearest_rank():
    summary = summarize(percentile_lines())
    assert percentiles(summary) == NEAREST
    assert summary["total"] == 32 and summary["malformed"] == 1
    row = summary["routes"]["GET /a"]
    assert row["count"] == 20 and row["mean_ms"] == 105.0 and row["errors"] == 0


def test_api_linear_on_request():
    assert percentiles(summarize(percentile_lines(), method="linear")) == LINEAR
    assert percentiles(summarize(percentile_lines(), method="nearest")) == NEAREST


def test_api_keeps_its_old_shape_for_the_dashboard():
    summary = summarize(SAMPLE.read_text().splitlines())
    orders = summary["routes"]["POST /api/orders"]
    assert {"count", "errors", "error_rate", "mean_ms", "p50_ms", "p95_ms"} <= set(orders)
    assert orders["mean_ms"] == 755.0 and orders["error_rate"] == 0.5
    assert orders["p50_ms"] == 310 and orders["p95_ms"] == 1200
    assert slowest_routes(SAMPLE, limit=1) == [("POST /api/orders", 755.0)]
    assert error_budget_burn(SAMPLE) == {"POST /api/orders": 500.0}


def run_cli(tmp_path, capsys, lines, *args):
    path = tmp_path / "gateway.log"
    path.write_text("".join(lines))
    assert main([str(path), *args]) == 0
    return capsys.readouterr().out


def test_cli_defaults_to_linear(tmp_path, capsys):
    data = json.loads(run_cli(tmp_path, capsys, percentile_lines(), "--json"))
    assert percentiles(data) == LINEAR


def test_cli_nearest_on_request(tmp_path, capsys):
    data = json.loads(run_cli(tmp_path, capsys, percentile_lines(), "--json",
                              "--percentile-method", "nearest"))
    assert percentiles(data) == NEAREST
    data = json.loads(run_cli(tmp_path, capsys, percentile_lines(), "--percentile-method",
                              "linear", "--json"))
    assert percentiles(data) == LINEAR


def test_table_has_percentile_columns(tmp_path, capsys):
    out = run_cli(tmp_path, capsys, percentile_lines())
    header = out.splitlines()[0].lower()
    assert "p50" in header and "p95" in header
    assert "190.5" in out
    assert "32 requests, 1 malformed lines" in out


WINDOW_LINES = [
    line("2026-11-02T09:59:59Z", "GET", "/w", 200, 10),          # before since
    line("2026-11-02T11:00:00+01:00", "GET", "/w", 200, 20),     # == since
    line("2026-11-02T05:30:00-05:00", "GET", "/w", 200, 30),
    line("2026-11-02T12:59:59+02:00", "GET", "/w", 200, 40),
    line("2026-11-02T11:00:00Z", "GET", "/w", 200, 50),          # == until
    line("2026-11-02T10:45:00+00:00", "GET", "/x", 500, 60),
    "oops\n",
    line("2026-11-03T10:30:00Z", "GET", "/y", 200, 70),          # day after
]


@pytest.fixture
def new_york_local_time():
    old = os.environ.get("TZ")
    os.environ["TZ"] = "America/New_York"
    time.tzset()
    yield
    if old is None:
        del os.environ["TZ"]
    else:
        os.environ["TZ"] = old
    time.tzset()


def test_since_until_window(tmp_path, capsys, new_york_local_time):
    data = json.loads(run_cli(tmp_path, capsys, WINDOW_LINES, "--json",
                              "--since", "2026-11-02T10:00:00",
                              "--until", "2026-11-02T13:00:00+02:00"))
    assert data["total"] == 4
    assert data["malformed"] == 1
    assert set(data["routes"]) == {"GET /w", "GET /x"}
    w = data["routes"]["GET /w"]
    assert w["count"] == 3 and w["mean_ms"] == 30.0
    assert (w["p50_ms"], w["p95_ms"]) == (30.0, 39.0)
    assert data["routes"]["GET /x"]["errors"] == 1


def test_window_with_one_bound_and_nearest(tmp_path, capsys, new_york_local_time):
    data = json.loads(run_cli(tmp_path, capsys, WINDOW_LINES, "--json",
                              "--percentile-method", "nearest",
                              "--since", "2026-11-02T10:30:00Z"))
    assert data["total"] == 5                      # 30, 40, 50, 60ms and the next day
    assert data["routes"]["GET /w"]["p95_ms"] == 50
    data = json.loads(run_cli(tmp_path, capsys, WINDOW_LINES, "--json",
                              "--until", "2026-11-02T10:00:00"))
    assert data["total"] == 1
    assert set(data["routes"]) == {"GET /w"}
    assert data["routes"]["GET /w"]["mean_ms"] == 10.0
