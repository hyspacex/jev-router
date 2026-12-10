"""Subscriptions and their changes."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date

from billing.plans import plan as lookup_plan


@dataclass(frozen=True)
class Subscription:
    customer: str
    plan_code: str
    anchor: date
    region: str

    @property
    def plan(self):
        return lookup_plan(self.plan_code)

    def with_plan(self, plan_code: str) -> "Subscription":
        lookup_plan(plan_code)  # validate
        return replace(self, plan_code=plan_code)
