"""The actions a target can run. Each takes (inputs, outputs, params)."""

from __future__ import annotations

import string
from pathlib import Path
from typing import Any, Callable

Action = Callable[[list[Path], list[Path], dict[str, Any]], None]


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def concat(inputs: list[Path], outputs: list[Path], params: dict[str, Any]) -> None:
    separator = params.get("separator", "")
    _write(outputs[0], separator.join(p.read_text() for p in inputs))


def upper(inputs: list[Path], outputs: list[Path], params: dict[str, Any]) -> None:
    _write(outputs[0], inputs[0].read_text().upper())


def wordcount(inputs: list[Path], outputs: list[Path], params: dict[str, Any]) -> None:
    words = sum(len(p.read_text().split()) for p in inputs)
    _write(outputs[0], f"{words}\n")


def render(inputs: list[Path], outputs: list[Path], params: dict[str, Any]) -> None:
    """Fill `$name` placeholders in inputs[0], line by line, from params["vars"]
    and from the remaining inputs (each available as `$<stem>`)."""
    variables = dict(params.get("vars", {}))
    for extra in inputs[1:]:
        variables[extra.stem] = extra.read_text().strip()
    outputs[0].parent.mkdir(parents=True, exist_ok=True)
    with open(outputs[0], "w") as out:
        for line in inputs[0].read_text().splitlines(keepends=True):
            out.write(string.Template(line).substitute(variables))


def copy(inputs: list[Path], outputs: list[Path], params: dict[str, Any]) -> None:
    for source, target in zip(inputs, outputs):
        _write(target, source.read_text())


ACTIONS: dict[str, Action] = {
    "concat": concat,
    "upper": upper,
    "wordcount": wordcount,
    "render": render,
    "copy": copy,
}
