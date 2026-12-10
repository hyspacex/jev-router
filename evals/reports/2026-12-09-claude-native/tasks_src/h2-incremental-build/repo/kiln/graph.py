"""Targets and the order to build them in."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from kiln.errors import CycleError, KilnfileError


@dataclass(frozen=True)
class Target:
    name: str
    action: str
    inputs: tuple[str, ...] = ()
    outputs: tuple[str, ...] = ()
    deps: tuple[str, ...] = ()
    params: Mapping[str, Any] = field(default_factory=dict)


def build_order(targets: Mapping[str, Target], goal: str) -> list[str]:
    """Targets to visit for `goal`, dependencies first (docs/DESIGN.md, Build order)."""
    if goal not in targets:
        raise KilnfileError(f"no target named {goal!r}")
    order: list[str] = []
    done: set[str] = set()
    stack: list[str] = []

    def visit(name: str) -> None:
        if name in done:
            return
        if name in stack:
            raise CycleError(stack[stack.index(name):] + [name])
        if name not in targets:
            raise KilnfileError(f"{stack[-1]} depends on unknown target {name!r}")
        stack.append(name)
        for dep in sorted(targets[name].deps):
            visit(dep)
        stack.pop()
        done.add(name)
        order.append(name)

    visit(goal)
    return order


def dependents(targets: Mapping[str, Target], name: str) -> set[str]:
    """Every target that depends on `name`, directly or not."""
    found: set[str] = set()
    frontier = [name]
    while frontier:
        current = frontier.pop()
        for target in targets.values():
            if current in target.deps and target.name not in found:
                found.add(target.name)
                frontier.append(target.name)
    return found
