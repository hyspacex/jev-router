"""The plan catalogue and regional tax rates."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Plan:
    code: str
    name: str
    monthly_cents: int


PLANS: dict[str, Plan] = {
    plan.code: plan
    for plan in (
        Plan("hobby", "Hobby", 900),
        Plan("basic", "Basic", 2900),
        Plan("team", "Team", 4999),
        Plan("pro", "Pro", 9900),
        Plan("scale", "Scale", 24900),
    )
}

# Basis points: 1025 is 10.25%.
TAX_RATES_BPS: dict[str, int] = {
    "WA": 1025,
    "OR": 0,
    "NY": 887,
    "TX": 825,
    "CA": 725,
    "GB": 2000,
}


def plan(code: str) -> Plan:
    try:
        return PLANS[code]
    except KeyError:
        raise ValueError(f"unknown plan {code!r}") from None


def tax_rate(region: str) -> int:
    try:
        return TAX_RATES_BPS[region]
    except KeyError:
        raise ValueError(f"no tax rate for region {region!r}") from None
