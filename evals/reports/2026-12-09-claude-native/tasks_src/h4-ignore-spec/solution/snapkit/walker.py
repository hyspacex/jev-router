"""Find the files that belong in a snapshot."""

from __future__ import annotations

import os
from pathlib import Path

from snapkit.config import ALWAYS_KEPT, SnapConfig, load_config, load_rules
from snapkit.ignore import IgnoreRules


def collect(root: str | Path, rules: IgnoreRules | None = None,
            config: SnapConfig | None = None) -> list[str]:
    """Relative `/`-separated paths of the files to snapshot, sorted.

    Directories are not listed, only the files in them. `rules` defaults to
    the rules for `root` (see `config.load_rules`). `.snapignore` and
    `snap.toml` at the root are always included.
    """
    root = Path(root)
    config = config or load_config(root)
    if rules is None:
        rules = load_rules(root, config)
    found: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=config.follow_symlinks):
        rel_dir = Path(dirpath).relative_to(root).as_posix()
        prefix = "" if rel_dir == "." else rel_dir + "/"
        # An excluded directory is not listed at all (rule 12).
        dirnames[:] = sorted(d for d in dirnames
                             if not rules.is_ignored(prefix + d, is_dir=True))
        for name in sorted(filenames):
            rel = prefix + name
            if rel in ALWAYS_KEPT:
                found.append(rel)
                continue
            if not rules.is_ignored(rel, is_dir=False):
                found.append(rel)
    return sorted(found)


def total_size(root: str | Path, paths: list[str]) -> int:
    root = Path(root)
    return sum((root / path).stat().st_size for path in paths)
