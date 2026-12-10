# billing

Monthly subscription invoicing for the hosting product. Finance owns the
rules below; the code must follow them exactly, because invoices are
reconciled against the payment processor to the cent.

```sh
python -m billing.cli events.json     # print every invoice the events produce
python -m pytest -q tests/
```

## Money

- Every amount is an integer number of **cents**. Nothing is ever stored or
  passed around as a float.
- Whenever a calculation produces a fraction of a cent, it is rounded to the
  nearest cent, and an exact half cent is rounded **away from zero**:
  12.5 → 13 and -12.5 → -13. Credits must mirror charges exactly.
- Amounts are displayed as `$1,234.56`, and negative amounts as `-$1,234.56`.

## Billing periods

- A subscription has an **anchor date**. Its billing periods are monthly and
  always start on the anchor's day of the month, or on the last day of the
  month when that month is too short. Each period start is computed from the
  anchor date itself, never from the previous period, so an anchor of
  January 31 gives periods starting January 31, February 28 (29 in leap
  years), March 31, April 30, May 31, and so on.
- A period runs from its start date up to, but not including, the next
  period's start date. A day belongs to exactly one period.

## Proration

- When a subscription changes plan part-way through a period, the customer is
  credited for the unused part of the old plan and charged for the rest of the
  period on the new plan, on one invoice dated the change date.
- The unused part runs from the change date (inclusive) to the end of the
  period (exclusive). The prorated amount is
  `price × days_used / days_in_period`, rounded as above.
- A change on the first day of a period credits the whole old price and
  charges the whole new price.

## Tax

- Tax is charged per invoice **line**, at the customer's regional rate
  (in basis points), rounded per line as above. A credit line carries a
  negative tax. The invoice tax is the sum of the line taxes.
- The invoice total is the sum of the line amounts plus the invoice tax.
