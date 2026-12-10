"""Render a summary as a table or JSON."""

from __future__ import annotations

import json

COLUMNS = [("count", 7), ("errors", 7), ("error_rate", 11), ("mean_ms", 9),
           ("p50_ms", 9), ("p95_ms", 9)]


def to_json(summary: dict) -> str:
    return json.dumps(summary, indent=2, sort_keys=True) + "\n"


def to_table(summary: dict) -> str:
    routes = sorted(summary["routes"].items(), key=lambda item: (-item[1]["count"], item[0]))
    width = max([len("route")] + [len(route) for route, _ in routes])
    header = "route".ljust(width) + "".join(name.rjust(size) for name, size in COLUMNS)
    lines = [header, "-" * len(header)]
    for route, row in routes:
        cells = []
        for name, size in COLUMNS:
            value = row[name]
            text = f"{value:.2%}" if name == "error_rate" else str(value)
            cells.append(text.rjust(size))
        lines.append(route.ljust(width) + "".join(cells))
    lines.append(f"{summary['total']} requests, {summary['malformed']} malformed lines")
    return "\n".join(lines) + "\n"
