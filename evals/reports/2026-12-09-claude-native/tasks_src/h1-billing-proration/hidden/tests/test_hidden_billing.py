from datetime import date

import pytest

from billing.invoice import change_invoice, renewal_invoice
from billing.money import apply_bps, div_round, format_cents
from billing.periods import Period, period_containing, periods_between
from billing.proration import prorate
from billing.render import render
from billing.subscriptions import Subscription


@pytest.mark.parametrize("n,d,want", [
    (25, 10, 3), (-25, 10, -3), (15, 10, 2), (-15, 10, -2),
    (7, 3, 2), (-7, 3, -2), (1, 2, 1), (-1, 2, -1), (5, -2, -3),
    (24, 10, 2), (-24, 10, -2), (0, 7, 0),
    (2 * 10**17 + 1, 2, 10**17 + 1),
])
def test_div_round_halves_away_from_zero(n, d, want):
    assert div_round(n, d) == want


def test_apply_bps_rounds_like_div_round():
    assert apply_bps(1000, 1025) == 103
    assert apply_bps(-1000, 1025) == -103
    assert apply_bps(6600, 1025) == 677


@pytest.mark.parametrize("cents,text", [
    (0, "$0.00"), (5, "$0.05"), (123456, "$1,234.56"),
    (-5, "-$0.05"), (-123456, "-$1,234.56"), (-100000000, "-$1,000,000.00"),
])
def test_format_cents(cents, text):
    assert format_cents(cents) == text


def test_periods_are_computed_from_the_anchor():
    anchor = date(2027, 1, 31)
    starts = [p.start for p in periods_between(anchor, date(2027, 1, 31), date(2028, 3, 1))]
    assert starts == [
        date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31), date(2027, 4, 30),
        date(2027, 5, 31), date(2027, 6, 30), date(2027, 7, 31), date(2027, 8, 31),
        date(2027, 9, 30), date(2027, 10, 31), date(2027, 11, 30), date(2027, 12, 31),
        date(2028, 1, 31), date(2028, 2, 29),
    ]


@pytest.mark.parametrize("anchor,day,start,end", [
    (date(2027, 1, 31), date(2027, 3, 30), date(2027, 2, 28), date(2027, 3, 31)),
    (date(2027, 1, 31), date(2027, 3, 31), date(2027, 3, 31), date(2027, 4, 30)),
    (date(2027, 1, 31), date(2027, 5, 30), date(2027, 4, 30), date(2027, 5, 31)),
    (date(2027, 1, 31), date(2028, 2, 29), date(2028, 2, 29), date(2028, 3, 31)),
    (date(2027, 1, 29), date(2027, 3, 1), date(2027, 2, 28), date(2027, 3, 29)),
    (date(2028, 1, 29), date(2028, 3, 28), date(2028, 2, 29), date(2028, 3, 29)),
    (date(2027, 1, 30), date(2027, 3, 29), date(2027, 2, 28), date(2027, 3, 30)),
    (date(2027, 8, 31), date(2028, 2, 29), date(2028, 2, 29), date(2028, 3, 31)),
])
def test_period_containing(anchor, day, start, end):
    period = period_containing(anchor, day)
    assert period == Period(start, end)
    assert day in period


def test_period_before_anchor_is_an_error():
    with pytest.raises(ValueError):
        period_containing(date(2027, 1, 31), date(2027, 1, 30))


def test_prorate_is_half_open():
    period = Period(date(2027, 3, 31), date(2027, 4, 30))
    assert prorate(9900, period, period.start, period.end) == 9900
    assert prorate(9900, period, period.end, period.end) == 0
    assert prorate(9900, period, date(2027, 4, 10), period.end) == 6600
    assert prorate(4999, period, date(2027, 4, 10), period.end) == 3333


def test_change_with_a_half_cent_of_tax():
    sub = Subscription("initech", "team", date(2027, 1, 31), "WA")
    invoice, _ = change_invoice(sub, "pro", date(2027, 4, 10))
    assert [(line.amount, line.tax) for line in invoice.lines] == [(-3333, -342), (6600, 677)]
    assert invoice.subtotal == 3267
    assert invoice.tax == 335
    assert invoice.total == 3602


def test_tax_is_rounded_per_line():
    sub = Subscription("hooli", "hobby", date(2027, 1, 31), "NY")
    invoice, _ = change_invoice(sub, "basic", date(2027, 2, 3))
    assert [(line.amount, line.tax) for line in invoice.lines] == [(-804, -71), (2589, 230)]
    assert invoice.tax == 159
    assert invoice.total == 1944


def test_march_upgrade_lines_and_tax():
    sub = Subscription("acme", "basic", date(2027, 1, 31), "WA")
    invoice, after = change_invoice(sub, "pro", date(2027, 3, 10))
    assert [(line.amount, line.tax) for line in invoice.lines] == [(-1965, -201), (6706, 687)]
    assert invoice.total == 5227
    assert after.plan_code == "pro" and after.anchor == sub.anchor


def test_change_on_the_first_day_of_a_period():
    sub = Subscription("umbrella", "basic", date(2027, 1, 31), "OR")
    invoice, _ = change_invoice(sub, "scale", date(2027, 3, 31))
    assert [line.amount for line in invoice.lines] == [-2900, 24900]
    assert invoice.total == 22000


def test_renewal_for_an_end_of_month_anchor():
    sub = Subscription("acme", "pro", date(2027, 1, 31), "GB")
    invoice = renewal_invoice(sub, date(2027, 5, 15))
    assert invoice.issued == date(2027, 4, 30)
    assert [(line.amount, line.tax) for line in invoice.lines] == [(9900, 1980)]
    assert invoice.total == 11880


def test_render_shows_negative_amounts_with_a_leading_minus():
    sub = Subscription("acme", "basic", date(2027, 1, 31), "WA")
    invoice, _ = change_invoice(sub, "pro", date(2027, 3, 10))
    text = render(invoice)
    assert "-$19.65" in text
    assert "-$2.01" in text
    assert "$52.27" in text
    assert "$-" not in text
