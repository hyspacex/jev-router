from datetime import date

from billing.periods import Period, add_months, period_containing


def test_add_months_clamps():
    assert add_months(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert add_months(date(2027, 11, 30), 3) == date(2028, 2, 29)


def test_mid_month_periods():
    anchor = date(2027, 3, 15)
    assert period_containing(anchor, date(2027, 3, 15)) == Period(date(2027, 3, 15), date(2027, 4, 15))
    assert period_containing(anchor, date(2027, 4, 14)) == Period(date(2027, 3, 15), date(2027, 4, 15))
    assert period_containing(anchor, date(2027, 4, 15)).start == date(2027, 4, 15)
