import json
from pathlib import Path

from logstat.api import summarize
from logstat.cli import main

SAMPLE = Path(__file__).resolve().parent.parent / "samples" / "gateway.log"


def test_summarize_sample():
    summary = summarize(SAMPLE.read_text().splitlines())
    assert summary["total"] == 6
    assert summary["malformed"] == 1
    orders = summary["routes"]["POST /api/orders"]
    assert orders["count"] == 2
    assert orders["errors"] == 1
    assert orders["error_rate"] == 0.5
    assert orders["mean_ms"] == 755.0
    assert summary["routes"]["GET /api/users/42"]["mean_ms"] == 101.5


def test_cli_json(capsys):
    assert main([str(SAMPLE), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["total"] == 6
    assert set(data["routes"]) == {"GET /api/users/42", "POST /api/orders", "GET /health",
                                   "GET /api/users/7"}


def test_cli_table(capsys):
    assert main([str(SAMPLE)]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0].startswith("route")
    assert "6 requests, 1 malformed lines" in out


def test_cli_top(capsys):
    assert main([str(SAMPLE), "--json", "--top", "2"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert [row["ms"] for row in data["slowest"]] == [1200, 310]
    assert data["slowest"][0]["ts"] == "2026-11-02T09:15:06Z"
