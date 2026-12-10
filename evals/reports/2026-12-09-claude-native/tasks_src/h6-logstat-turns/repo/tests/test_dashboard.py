from pathlib import Path

from dashboard.panel import error_budget_burn, slowest_routes

SAMPLE = Path(__file__).resolve().parent.parent / "samples" / "gateway.log"


def test_slowest_routes():
    assert slowest_routes(SAMPLE, limit=2) == [("POST /api/orders", 755.0),
                                               ("GET /api/users/42", 101.5)]


def test_error_budget_burn():
    assert error_budget_burn(SAMPLE) == {"POST /api/orders": 500.0}
