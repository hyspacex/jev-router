"""`python -m snapkit.cli {list,manifest,pack} ROOT [OUT]`."""

from __future__ import annotations

import argparse
import sys

from snapkit.archive import pack
from snapkit.config import load_config
from snapkit.manifest import build_manifest, to_json
from snapkit.walker import collect


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="snap")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("list", "manifest"):
        sub.add_parser(name).add_argument("root")
    pack_parser = sub.add_parser("pack")
    pack_parser.add_argument("root")
    pack_parser.add_argument("out")
    args = parser.parse_args(argv)

    config = load_config(args.root)
    paths = collect(args.root, config=config)
    if args.command == "list":
        for path in paths:
            print(path)
        return 0
    entries = build_manifest(args.root, paths)
    if args.command == "manifest":
        sys.stdout.write(to_json(entries))
        return 0
    out = pack(args.root, entries, args.out, compression=config.compression)
    print(f"wrote {out} ({len(entries)} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
