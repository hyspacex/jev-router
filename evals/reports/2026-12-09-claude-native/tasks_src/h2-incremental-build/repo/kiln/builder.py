"""Bring targets up to date. The rules are in docs/DESIGN.md."""

from __future__ import annotations

from pathlib import Path
from typing import Mapping

from kiln.actions import ACTIONS
from kiln.cache import BuildCache
from kiln.errors import BuildError, MissingInputError
from kiln.graph import Target, build_order
from kiln.hashing import canonical, combine, digest_file

CACHE_FILE = Path(".kiln") / "cache.json"


class Builder:
    def __init__(self, root: str | Path, targets: Mapping[str, Target]) -> None:
        self.root = Path(root)
        self.targets = dict(targets)
        self.cache = BuildCache(self.root / CACHE_FILE)
        # Hashing is the slow part of a no-op build, so remember digests.
        self._digests: dict[str, str | None] = {}
        self.stats = {"hashed": 0, "ran": 0}

    def _digest(self, rel: str) -> str | None:
        if rel not in self._digests:
            path = self.root / rel
            if path.exists():
                self.stats["hashed"] += 1
                self._digests[rel] = digest_file(path)
            else:
                self._digests[rel] = None
        return self._digests[rel]

    def fingerprint(self, target: Target) -> str:
        parts = [target.action, canonical(dict(target.params))]
        for rel in target.inputs:
            parts.append(rel)
            parts.append(self._digest(rel) or "-")
        return combine(parts)

    def _outputs_exist(self, target: Target) -> bool:
        return all((self.root / rel).exists() for rel in target.outputs)

    def _run(self, target: Target) -> None:
        for rel in target.inputs:
            if not (self.root / rel).exists():
                raise MissingInputError(target.name, rel)
        action = ACTIONS[target.action]
        try:
            action([self.root / p for p in target.inputs],
                   [self.root / p for p in target.outputs],
                   dict(target.params))
        except Exception as exc:
            raise BuildError(target.name, str(exc)) from exc

    def build(self, goal: str) -> list[str]:
        """Bring `goal` up to date; return the names of the targets that ran."""
        self.stats = {"hashed": 0, "ran": 0}
        order = build_order(self.targets, goal)
        # Work out what is stale before touching anything.
        plan = {name: self.fingerprint(self.targets[name]) for name in order}
        ran: list[str] = []
        for name in order:
            target = self.targets[name]
            if self.cache.get(name) == plan[name] and self._outputs_exist(target):
                continue
            self._run(target)
            self.cache.record(name, plan[name])
            ran.append(name)
        self.cache.save()
        self.stats["ran"] = len(ran)
        return ran

    def clean(self) -> list[str]:
        removed = []
        for target in self.targets.values():
            for rel in target.outputs:
                path = self.root / rel
                if path.exists():
                    path.unlink()
                    removed.append(rel)
        self.cache.clear()
        self.cache.save()
        return sorted(removed)
