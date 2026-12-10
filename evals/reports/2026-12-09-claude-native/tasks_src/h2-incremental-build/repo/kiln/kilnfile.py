"""Read Kilnfile.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from kiln.actions import ACTIONS
from kiln.errors import KilnfileError
from kiln.graph import Target

FIELDS = {"action", "inputs", "outputs", "deps", "params"}


def parse(data: dict[str, Any]) -> dict[str, Target]:
    raw = data.get("targets")
    if not isinstance(raw, dict) or not raw:
        raise KilnfileError("Kilnfile needs a non-empty 'targets' object")
    targets: dict[str, Target] = {}
    for name, spec in raw.items():
        unknown = set(spec) - FIELDS
        if unknown:
            raise KilnfileError(f"{name}: unknown fields {sorted(unknown)}")
        action = spec.get("action")
        if action not in ACTIONS:
            raise KilnfileError(f"{name}: unknown action {action!r}")
        outputs = tuple(spec.get("outputs", ()))
        if not outputs:
            raise KilnfileError(f"{name}: a target needs at least one output")
        targets[name] = Target(
            name=name,
            action=action,
            inputs=tuple(spec.get("inputs", ())),
            outputs=outputs,
            deps=tuple(spec.get("deps", ())),
            params=dict(spec.get("params", {})),
        )
    for target in targets.values():
        for dep in target.deps:
            if dep not in targets:
                raise KilnfileError(f"{target.name}: unknown dep {dep!r}")
    owners: dict[str, str] = {}
    for target in targets.values():
        for out in target.outputs:
            if out in owners:
                raise KilnfileError(f"{out} is written by both {owners[out]} and {target.name}")
            owners[out] = target.name
    return targets


def load(root: str | Path) -> dict[str, Target]:
    path = Path(root) / "Kilnfile.json"
    try:
        return parse(json.loads(path.read_text()))
    except FileNotFoundError:
        raise KilnfileError(f"no Kilnfile.json in {root}") from None
