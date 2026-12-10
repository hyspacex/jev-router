"""Ignore rules for snapshots.

The format is defined in docs/IGNORE_FORMAT.md. Callers use `IgnoreRules`,
`IgnoreRules.from_lines`, `IgnoreRules.from_file`, `is_ignored` and `len()`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class Pattern:
    source: str
    negated: bool
    dir_only: bool
    anchored: bool
    regex: re.Pattern[str]

    def matches(self, path: str, is_dir: bool) -> bool:
        if self.dir_only and not is_dir:
            return False
        subject = path if self.anchored else path.rsplit("/", 1)[-1]
        return self.regex.fullmatch(subject) is not None


def _strip_trailing_spaces(line: str) -> str:
    end = len(line)
    while end > 0 and line[end - 1] == " ":
        backslashes = 0
        i = end - 2
        while i >= 0 and line[i] == "\\":
            backslashes += 1
            i -= 1
        if backslashes % 2 == 1:
            break
        end -= 1
    return line[:end]


def _split_components(pattern: str) -> list[str]:
    """Split on unescaped `/`, keeping escapes in place."""
    parts, current, i = [], [], 0
    while i < len(pattern):
        ch = pattern[i]
        if ch == "\\" and i + 1 < len(pattern):
            current.append(pattern[i:i + 2])
            i += 2
            continue
        if ch == "/":
            parts.append("".join(current))
            current = []
        else:
            current.append(ch)
        i += 1
    parts.append("".join(current))
    return parts


def _translate_component(comp: str) -> str:
    out: list[str] = []
    i, n = 0, len(comp)
    while i < n:
        ch = comp[i]
        if ch == "\\":
            if i + 1 < n:
                out.append(re.escape(comp[i + 1]))
            i += 2
            continue
        if ch == "*":
            while i < n and comp[i] == "*":
                i += 1
            out.append("[^/]*")
            continue
        if ch == "?":
            out.append("[^/]")
            i += 1
            continue
        if ch == "[":
            parsed = _parse_set(comp, i)
            if parsed is None:
                out.append(re.escape("["))
                i += 1
                continue
            regex, i = parsed
            out.append(regex)
            continue
        out.append(re.escape(ch))
        i += 1
    return "".join(out)


def _parse_set(comp: str, start: int) -> tuple[str, int] | None:
    """Parse `[...]` at `start`; None when there is no closing bracket."""
    i = start + 1
    negate = False
    if i < len(comp) and comp[i] == "!":
        negate = True
        i += 1
    items: list[str] = []
    first = True
    while i < len(comp):
        ch = comp[i]
        if ch == "]" and not first:
            body = "".join(items)
            regex = f"[^/{body}]" if negate else f"(?!/)[{body}]"
            return regex, i + 1
        first = False
        if ch == "\\" and i + 1 < len(comp):
            ch = comp[i + 1]
            i += 1
        if i + 2 < len(comp) and comp[i + 1] == "-" and comp[i + 2] != "]":
            low, high = ch, comp[i + 2]
            if high == "\\" and i + 3 < len(comp):
                high = comp[i + 3]
                i += 1
            items.append(f"{re.escape(low)}-{re.escape(high)}")
            i += 3
            continue
        items.append(re.escape(ch))
        i += 1
    return None


def compile_pattern(line: str) -> Pattern | None:
    """One `.snapignore` line as a Pattern, or None for blanks and comments."""
    line = line.rstrip("\n")
    if line.endswith("\r"):
        line = line[:-1]
    if line.startswith("#"):
        return None
    line = _strip_trailing_spaces(line)
    if line.endswith("\\") and not line.endswith("\\\\"):
        line = line[:-1]
    if not line:
        return None
    source = line
    negated = line.startswith("!")
    if negated:
        line = line[1:]
    dir_only = line.endswith("/") and not line.endswith("\\/")
    if dir_only:
        line = line[:-1]
    if not line:
        return None
    components = _split_components(line)
    anchored = len(components) > 1
    if anchored and components[0] == "":
        components = components[1:]
    if not anchored:
        regex = _translate_component(components[0])
        return Pattern(source, negated, dir_only, False, re.compile(regex, re.DOTALL))

    pieces: list[str] = []
    need_separator = False
    last = len(components) - 1
    for index, comp in enumerate(components):
        if comp == "**" and len(components) > 1:
            if index == 0:
                pieces.append("(?:.*/)?")
                need_separator = False
                continue
            if index == last:
                pieces.append("/.+")
                continue
            pieces.append("(?:/.*)?")
            continue
        if need_separator:
            pieces.append("/")
        pieces.append(_translate_component(comp))
        need_separator = True
    return Pattern(source, negated, dir_only, True, re.compile("".join(pieces), re.DOTALL))


class IgnoreRules:
    """An ordered list of ignore patterns."""

    def __init__(self, patterns: list[Pattern]) -> None:
        self._patterns = patterns

    @classmethod
    def from_lines(cls, lines: Iterable[str]) -> "IgnoreRules":
        """Build rules from the lines of a `.snapignore` (with or without line endings)."""
        patterns = []
        for line in lines:
            pattern = compile_pattern(line)
            if pattern is not None:
                patterns.append(pattern)
        return cls(patterns)

    @classmethod
    def from_file(cls, path: str | Path) -> "IgnoreRules":
        """Rules from a file; a missing file gives no rules."""
        path = Path(path)
        if not path.exists():
            return cls([])
        text = path.read_bytes().decode("utf-8")
        return cls.from_lines(text.split("\n"))

    def __len__(self) -> int:
        """The number of patterns (comments and blank lines are not patterns)."""
        return len(self._patterns)

    def __add__(self, other: "IgnoreRules") -> "IgnoreRules":
        """Rules from `self` followed by rules from `other` (so `other` wins)."""
        return IgnoreRules(self._patterns + other._patterns)

    def _decide(self, path: str, is_dir: bool) -> bool:
        ignored = False
        for pattern in self._patterns:
            if pattern.matches(path, is_dir):
                ignored = not pattern.negated
        return ignored

    def is_ignored(self, path: str, is_dir: bool = False) -> bool:
        """Whether `path` (relative, `/`-separated) is excluded from the snapshot.

        `is_dir` says whether the path is a directory. A path inside an
        excluded directory is excluded whatever later patterns say.
        """
        path = path.strip("/")
        if not path or path == ".":
            return False
        parts = path.split("/")
        for depth in range(1, len(parts)):
            if self._decide("/".join(parts[:depth]), True):
                return True
        return self._decide(path, is_dir)
