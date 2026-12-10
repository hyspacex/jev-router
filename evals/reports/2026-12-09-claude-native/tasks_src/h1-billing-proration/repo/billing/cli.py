"""Replay subscription events and print the invoices they produce.

events.json:

    {"subscriptions": [{"customer": "acme", "plan": "basic",
                        "anchor": "2027-01-31", "region": "WA"}],
     "events": [{"customer": "acme", "type": "renew", "on": "2027-02-28"},
                {"customer": "acme", "type": "change", "on": "2027-03-10",
                 "plan": "pro"}]}
"""

from __future__ import annotations

import json
import sys
from datetime import date

from billing.invoice import change_invoice, renewal_invoice
from billing.render import render
from billing.subscriptions import Subscription


def replay(data: dict) -> list:
    subs = {
        s["customer"]: Subscription(s["customer"], s["plan"], date.fromisoformat(s["anchor"]),
                                    s["region"])
        for s in data["subscriptions"]
    }
    invoices = []
    for event in sorted(data["events"], key=lambda e: e["on"]):
        sub = subs[event["customer"]]
        on = date.fromisoformat(event["on"])
        if event["type"] == "renew":
            invoices.append(renewal_invoice(sub, on))
        elif event["type"] == "change":
            invoice, subs[sub.customer] = change_invoice(sub, event["plan"], on)
            invoices.append(invoice)
        else:
            raise ValueError(f"unknown event type {event['type']!r}")
    return invoices


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    with open(argv[0]) as handle:
        data = json.load(handle)
    for invoice in replay(data):
        sys.stdout.write(render(invoice))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
