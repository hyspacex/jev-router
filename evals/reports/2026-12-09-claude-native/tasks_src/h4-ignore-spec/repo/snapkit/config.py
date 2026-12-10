"""Per-root configuration: `snap.toml` and `.snapignore`."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from snapkit.ignore import IgnoreRules

CONFIG_NAME = "snap.toml"
IGNORE_NAME = ".snapignore"
ALWAYS_KEPT = (CONFIG_NAME, IGNORE_NAME)


@dataclass
class SnapConfig:
    extra_ignore: list[str] = field(default_factory=list)
    compression: str = "none"  # "none" or "gz"
    follow_symlinks: bool = False


def load_config(root: str | Path) -> SnapConfig:
    path = Path(root) / CONFIG_NAME
    if not path.exists():
        return SnapConfig()
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    extra = data.get("extra_ignore", [])
    if not isinstance(extra, list) or not all(isinstance(item, str) for item in extra):
        raise ValueError(f"{path}: extra_ignore must be a list of strings")
    compression = data.get("compression", "none")
    if compression not in ("none", "gz"):
        raise ValueError(f"{path}: compression must be 'none' or 'gz'")
    return SnapConfig(extra_ignore=extra, compression=compression,
                      follow_symlinks=bool(data.get("follow_symlinks", False)))


def load_rules(root: str | Path, config: SnapConfig | None = None) -> IgnoreRules:
    """The ignore rules that apply to `root`."""
    config = config or load_config(root)
    from_file = IgnoreRules.from_file(Path(root) / IGNORE_NAME)
    extra = IgnoreRules.from_lines(config.extra_ignore)
    # extra_ignore is the site-wide default list; a project's own .snapignore
    # is more specific, so it goes last and can override the defaults.
    return extra + from_file
