"""`python -m kiln.cli {build,watch,clean} [GOAL]`."""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from kiln.builder import Builder
from kiln.errors import KilnError
from kiln.kilnfile import load


def _snapshot(root: Path) -> dict[str, float]:
    seen = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != ".kiln"]
        for name in filenames:
            path = Path(dirpath) / name
            seen[str(path)] = path.stat().st_mtime
    return seen


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kiln")
    parser.add_argument("command", choices=["build", "watch", "clean"])
    parser.add_argument("goal", nargs="?")
    parser.add_argument("-C", "--directory", default=".")
    args = parser.parse_args(argv)
    root = Path(args.directory)
    try:
        builder = Builder(root, load(root))
        if args.command == "clean":
            for rel in builder.clean():
                print(f"removed {rel}")
            return 0
        if not args.goal:
            parser.error("build and watch need a GOAL")
        ran = builder.build(args.goal)
        print(f"ran {len(ran)}: {' '.join(ran) or '-'} (hashed {builder.stats['hashed']})")
        if args.command == "build":
            return 0
        before = _snapshot(root)
        while True:  # pragma: no cover - interactive
            time.sleep(0.5)
            now = _snapshot(root)
            if now != before:
                ran = builder.build(args.goal)
                print(f"ran {len(ran)}: {' '.join(ran) or '-'}")
                before = _snapshot(root)
    except KilnError as exc:
        print(f"kiln: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
