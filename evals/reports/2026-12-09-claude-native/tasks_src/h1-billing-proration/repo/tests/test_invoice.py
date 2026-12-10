from datetime import date

from billing.invoice import change_invoice, renewal_invoice
from billing.subscriptions import Subscription


def test_renewal_mid_month_anchor():
    sub = Subscription("globex", "team", date(2027, 3, 15), "OR")
    invoice = renewal_invoice(sub, date(2027, 6, 20))
    assert invoice.issued == date(2027, 6, 15)
    assert [line.amount for line in invoice.lines] == [4999]
    assert invoice.total == 4999


def test_upgrade_in_march_for_an_end_of_month_anchor():
    # Reported by finance: acme is anchored on Jan 31 and moved from Basic to
    # Pro on March 10. The processor charged $52.27, which finance confirmed
    # by hand from the README rules; we produce something else.
    sub = Subscription("acme", "basic", date(2027, 1, 31), "WA")
    invoice, after = change_invoice(sub, "pro", date(2027, 3, 10))
    assert [line.amount for line in invoice.lines] == [-1965, 6706]
    assert invoice.total == 5227
    assert after.plan_code == "pro"
