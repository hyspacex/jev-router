from billing.money import apply_bps, div_round, format_cents


def test_div_round():
    assert div_round(10, 4) == 3
    assert div_round(10, 3) == 3
    assert div_round(-10, 3) == -3


def test_apply_bps():
    assert apply_bps(10_000, 825) == 825


def test_format_cents():
    assert format_cents(123456) == "$1,234.56"
    assert format_cents(5) == "$0.05"
