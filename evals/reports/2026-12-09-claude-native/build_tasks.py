#!/usr/bin/env python
"""Assemble the hard coding-session tasks from `tasks_src/` into `tasks/`.

Each `tasks_src/<id>/` holds:

    task.yaml   id, family, description, prompt, optional turns, check.command,
                expect_fail_before, caps, and an optional `validate` block that
                only validate_tasks.py reads (it is not copied into the build)
    repo/       the fixture repository, written to `repo.files`
    hidden/     hidden test files at their in-repo paths, written to
                `check.hidden_files`
    solution/   a reference solution overlay; never copied into the build

The output is one `tasks/<id>.yaml` per task in the standard session-task
format (evals/session_tasks/README.md), with every file inlined as a literal
block scalar. After writing, each file is loaded back and every repository and
hidden file is compared byte for byte with its source.

    python build_tasks.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
SRC = HERE / "tasks_src"
OUT = HERE / "tasks"

DEFAULT_TOOLS = ["list_files", "read_file", "write_file", "run_command"]
SKIP_NAMES = {"__pycache__", ".pytest_cache", ".DS_Store"}


def read_tree(root: Path) -> dict[str, str]:
    files: dict[str, str] = {}
    if not root.exists():
        return files
    for path in sorted(root.rglob("*")):
        if any(part in SKIP_NAMES for part in path.relative_to(root).parts):
            continue
        if path.is_file():
            if path.suffix == ".pyc":
                continue
            files[path.relative_to(root).as_posix()] = path.read_bytes().decode("utf-8")
    return files


def scalar(value) -> str:
    """A YAML scalar for short values; JSON strings are valid YAML."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    return json.dumps(value, ensure_ascii=False)


def block(text: str, indent: int) -> str:
    """A literal block scalar body for `text`, indented by `indent` spaces.

    Returns the header (`|`, `|-` or `|+`, with an indentation indicator when
    the first line starts with a space) followed by the indented lines.
    """
    if text == "":
        return '""'
    if text.endswith("\n\n") or text == "\n":
        chomp = "+"
    elif text.endswith("\n"):
        chomp = ""
    else:
        chomp = "-"
    body = text[:-1] if text.endswith("\n") else text
    lines = body.split("\n")
    first_nonempty = next((line for line in lines if line != ""), "")
    indicator = "2" if first_nonempty.startswith((" ", "\t")) else ""
    pad = " " * indent
    out = ["|" + indicator + chomp]
    for line in lines:
        out.append(pad + line if line else "")
    return "\n".join(out)


def key_block(key: str, text: str, indent: int) -> str:
    pad = " " * indent
    return f"{pad}{scalar(key) if needs_quote(key) else key}: {block(text, indent + 2)}"


def needs_quote(key: str) -> bool:
    return not all(ch.isalnum() or ch in "_-./" for ch in key)


def expect_fail_before(task: dict) -> bool:
    """Accepted at the top level of task.yaml or under `check`; emitted under `check`."""
    value = task.get("expect_fail_before", task["check"].get("expect_fail_before", True))
    return bool(value)


def emit(task: dict, repo_files: dict[str, str], hidden: dict[str, str]) -> str:
    lines: list[str] = []
    lines.append(f"id: {scalar(task['id'])}")
    lines.append(f"family: {scalar(task['family'])}")
    lines.append(key_block("description", task["description"].strip() + "\n", 0))
    lines.append(key_block("prompt", task["prompt"].strip() + "\n", 0))
    turns = task.get("turns") or []
    if turns:
        lines.append("turns:")
        for turn in turns:
            lines.append("  - " + block(turn.strip() + "\n", 4))
    tools = task.get("allowed_tools") or DEFAULT_TOOLS
    lines.append("allowed_tools: [" + ", ".join(tools) + "]")
    lines.append("repo:")
    lines.append("  files:")
    for name, body in repo_files.items():
        lines.append(key_block(name, body, 4))
    check = task["check"]
    lines.append("check:")
    lines.append("  command: [" + ", ".join(scalar(part) if needs_quote(part) else part
                                           for part in check["command"]) + "]")
    lines.append("  hidden_files:")
    for name, body in hidden.items():
        lines.append(key_block(name, body, 4))
    lines.append(f"  expect_fail_before: {scalar(expect_fail_before(task))}")
    caps = task.get("caps") or {}
    if caps:
        lines.append("caps:")
        for key, value in caps.items():
            lines.append(f"  {key}: {scalar(value)}")
    return "\n".join(lines) + "\n"


def build_one(src: Path) -> tuple[Path, list[str]]:
    problems: list[str] = []
    task = yaml.safe_load((src / "task.yaml").read_text())
    task_id = task["id"]
    if task_id != src.name:
        problems.append(f"{src.name}: id {task_id!r} does not match its directory")
    repo_files = read_tree(src / "repo")
    hidden = read_tree(src / "hidden")
    for name in hidden:
        if name in repo_files:
            problems.append(f"{task_id}: hidden file {name} shadows a repository file")
    text = emit(task, repo_files, hidden)
    out = OUT / f"{task_id}.yaml"
    out.write_text(text)

    # Round trip: every file must come back byte for byte.
    loaded = yaml.safe_load(out.read_text())
    if loaded["repo"]["files"] != repo_files:
        for name, body in repo_files.items():
            if loaded["repo"]["files"].get(name) != body:
                problems.append(f"{task_id}: repo file {name} does not round-trip")
    if loaded["check"]["hidden_files"] != hidden:
        for name, body in hidden.items():
            if loaded["check"]["hidden_files"].get(name) != body:
                problems.append(f"{task_id}: hidden file {name} does not round-trip")
    for key in ("id", "family"):
        if loaded.get(key) != task.get(key):
            problems.append(f"{task_id}: {key} does not round-trip")
    if loaded["check"].get("expect_fail_before") is not expect_fail_before(task):
        problems.append(f"{task_id}: expect_fail_before does not round-trip")
    if loaded["prompt"] != task["prompt"].strip() + "\n":
        problems.append(f"{task_id}: prompt does not round-trip")
    if [t for t in loaded.get("turns") or []] != [t.strip() + "\n" for t in task.get("turns") or []]:
        problems.append(f"{task_id}: turns do not round-trip")
    if loaded["check"]["command"] != task["check"]["command"]:
        problems.append(f"{task_id}: check.command does not round-trip")
    if "validate" in loaded or "solution" in loaded:
        problems.append(f"{task_id}: build leaked validator-only keys")

    # The reference solution must never appear in the built task.
    solution = read_tree(src / "solution")
    built = out.read_text()
    for name, body in solution.items():
        if repo_files.get(name) == body:
            continue
        if body.strip() and body.strip() in loaded["repo"]["files"].get(name, ""):
            problems.append(f"{task_id}: solution file {name} appears in the repo")
        # Compare on the inlined form too, so an indented copy is caught.
        indented = "\n".join(("    " + line) if line else "" for line in body.rstrip("\n").split("\n"))
        if len(body.strip()) > 40 and indented in built:
            problems.append(f"{task_id}: solution file {name} appears in the built YAML")
    return out, problems


def main() -> int:
    OUT.mkdir(exist_ok=True)
    problems: list[str] = []
    for src in sorted(p for p in SRC.iterdir() if (p / "task.yaml").exists()):
        out, found = build_one(src)
        problems.extend(found)
        print(f"built {out.relative_to(HERE)}")
    for problem in problems:
        print("PROBLEM:", problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
