"""Plain-text invoices."""

from __future__ import annotations

from billing.invoice import Invoice
from billing.money import format_cents


def render(invoice: Invoice) -> str:
    rows = [f"Invoice for {invoice.customer}, {invoice.issued.isoformat()}"]
    for line in invoice.lines:
        rows.append(f"  {line.description:<40} {format_cents(line.amount):>12}"
                    f"  tax {format_cents(line.tax):>10}")
    rows.append(f"  {'Subtotal':<40} {format_cents(invoice.subtotal):>12}")
    rows.append(f"  {'Tax':<40} {format_cents(invoice.tax):>12}")
    rows.append(f"  {'Total':<40} {format_cents(invoice.total):>12}")
    return "\n".join(rows) + "\n"
