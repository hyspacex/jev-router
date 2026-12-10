"""Build invoices from subscription events."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from billing.money import apply_bps
from billing.periods import period_containing
from billing.plans import plan as lookup_plan
from billing.plans import tax_rate
from billing.proration import prorate
from billing.subscriptions import Subscription


@dataclass(frozen=True)
class Line:
    description: str
    amount: int
    tax: int = 0


@dataclass
class Invoice:
    customer: str
    issued: date
    lines: list[Line] = field(default_factory=list)

    @property
    def subtotal(self) -> int:
        return sum(line.amount for line in self.lines)

    @property
    def tax(self) -> int:
        return sum(line.tax for line in self.lines)

    @property
    def total(self) -> int:
        return self.subtotal + self.tax


def _with_tax(lines: list[Line], region: str) -> list[Line]:
    rate = tax_rate(region)
    # Tax the subtotal once and put it on the last line: rounding once is
    # fairer to the customer than rounding every line.
    subtotal = sum(line.amount for line in lines)
    taxed = [Line(line.description, line.amount, 0) for line in lines]
    if taxed:
        last = taxed[-1]
        taxed[-1] = Line(last.description, last.amount, apply_bps(subtotal, rate))
    return taxed


def renewal_invoice(sub: Subscription, on: date) -> Invoice:
    """The invoice issued at the start of the period that holds `on`."""
    period = period_containing(sub.anchor, on)
    line = Line(f"{sub.plan.name} {period.start}..{period.end}", sub.plan.monthly_cents)
    return Invoice(sub.customer, period.start, _with_tax([line], sub.region))


def change_invoice(sub: Subscription, new_plan: str, on: date) -> tuple[Invoice, Subscription]:
    """Credit the rest of the period on the old plan and charge it on the new one."""
    new = lookup_plan(new_plan)
    period = period_containing(sub.anchor, on)
    credit = -prorate(sub.plan.monthly_cents, period, on, period.end)
    charge = prorate(new.monthly_cents, period, on, period.end)
    lines = [
        Line(f"Unused {sub.plan.name} {on}..{period.end}", credit),
        Line(f"{new.name} {on}..{period.end}", charge),
    ]
    return Invoice(sub.customer, on, _with_tax(lines, sub.region)), sub.with_plan(new_plan)
