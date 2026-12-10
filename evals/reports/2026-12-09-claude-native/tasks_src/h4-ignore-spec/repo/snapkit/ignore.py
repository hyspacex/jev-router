"""Ignore rules for snapshots.

The format is defined in docs/IGNORE_FORMAT.md.

TODO(snap-112): this is still the stand-in from the first prototype. It only
matches the last path component with fnmatch, so anchored patterns, `**`,
escapes and directory rules do not work. Callers only use `IgnoreRules`,
`IgnoreRules.from_lines`, `IgnoreRules.from_file`, `is_ignored` and `len()`.
"""

from __future__ import annotations

import fnmatch
from pathlib import Path
from typing import Iterable


class IgnoreRules:
    """An ordered list of ignore patterns."""

    def __init__(self, patterns: list[str]) -> None:
        self._patterns = patterns

    @classmethod
    def from_lines(cls, lines: Iterable[str]) -> "IgnoreRules":
        """Build rules from the lines of a `.snapignore` (with or without line endings)."""
        patterns = []
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            patterns.append(line)
        return cls(patterns)

    @classmethod
    def from_file(cls, path: str | Path) -> "IgnoreRules":
        """Rules from a file; a missing file gives no rules."""
        path = Path(path)
        if not path.exists():
            return cls([])
        return cls.from_lines(path.read_text(encoding="utf-8").splitlines(keepends=True))

    def __len__(self) -> int:
        """The number of patterns (comments and blank lines are not patterns)."""
        return len(self._patterns)

    def __add__(self, other: "IgnoreRules") -> "IgnoreRules":
        """Rules from `self` followed by rules from `other` (so `other` wins)."""
        return IgnoreRules(self._patterns + other._patterns)

    def is_ignored(self, path: str, is_dir: bool = False) -> bool:
        """Whether `path` (relative, `/`-separated) is excluded from the snapshot.

        `is_dir` says whether the path is a directory.
        """
        name = path.rsplit("/", 1)[-1]
        ignored = False
        for pattern in self._patterns:
            negated = pattern.startswith("!")
            if negated:
                pattern = pattern[1:]
            if fnmatch.fnmatchcase(name, pattern.rstrip("/")):
                ignored = not negated
        return ignored
