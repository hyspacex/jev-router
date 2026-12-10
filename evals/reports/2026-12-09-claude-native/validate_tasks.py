#!/usr/bin/env python
"""Validate the built hard tasks against their reference solutions.

For every `tasks/<id>.yaml`, in fresh temporary directories:

  (a) the check fails on the untouched repository plus the hidden files;
  (b) the check passes on the repository plus the solution overlay plus the
      hidden files, inside the 60-second budget;
  (c) the repository's own visible tests behave as the prompt implies: the
      `validate.visible_before` outcome on the untouched repository (pass or
      fail, from tasks_src/<id>/task.yaml) and a pass with the solution.

It also checks that the built YAML still matches tasks_src byte for byte and
that the solution never appears in it. Exits non-zero on any violation.

`python` in a check command resolves to the virtualenv's interpreter:
evals/.cache/claude-native-2026-12-09/venv (created with `uv venv` and
`uv pip install pytest` when missing).

    python validate_tasks.py [task-id ...]
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
EVALS = HERE.parents[1]
SRC = HERE / "tasks_src"
OUT = HERE / "tasks"
VENV = EVALS / ".cache" / "claude-native-2026-12-09" / "venv"
BUDGET_SECONDS = 60.0

sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
from build_tasks import read_tree  # noqa: E402


def ensure_venv() -> Path:
    python = VENV / "bin" / "python"
    if not python.exists():
        VENV.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["uv", "venv", "--python", "3.13", str(VENV)], check=True)
        subprocess.run(["uv", "pip", "install", "--python", str(python), "pytest"], check=True)
    return python


def write_files(root: Path, files: dict[str, str]) -> None:
    for name, body in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body.encode("utf-8"))


def run(command: list[str], cwd: Path, python: Path) -> tuple[int, float, str]:
    argv = [str(python) if part == "python" else part for part in command]
    env = {
        "PATH": f"{python.parent}{os.pathsep}/usr/bin:/bin",
        "HOME": str(cwd),
        "PYTHONDONTWRITEBYTECODE": "1",
        "LANG": "C.UTF-8",
        "TZ": "UTC",
    }
    start = time.monotonic()
    try:
        proc = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True,
                              timeout=BUDGET_SECONDS * 3)
    except subprocess.TimeoutExpired as exc:
        out = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
        return 124, time.monotonic() - start, out + "\n[timed out]"
    return proc.returncode, time.monotonic() - start, proc.stdout + proc.stderr


def tail(text: str, lines: int = 25) -> str:
    return "\n".join(text.rstrip().splitlines()[-lines:])


def validate(task_path: Path, python: Path) -> list[str]:
    problems: list[str] = []
    task = yaml.safe_load(task_path.read_text())
    task_id = task["id"]
    src = SRC / task_id
    meta = yaml.safe_load((src / "task.yaml").read_text()).get("validate") or {}
    repo = task["repo"]["files"]
    hidden = task["check"]["hidden_files"]
    command = task["check"]["command"]
    solution = read_tree(src / "solution")

    if repo != read_tree(src / "repo"):
        problems.append("built repo.files differ from tasks_src (rebuild)")
    if hidden != read_tree(src / "hidden"):
        problems.append("built hidden_files differ from tasks_src (rebuild)")
    built_text = task_path.read_text()
    for name, body in solution.items():
        if repo.get(name) != body and len(body.strip()) > 40:
            if body in built_text or body.strip() in repo.get(name, ""):
                problems.append(f"solution file {name} leaks into the built task")
    if task["check"].get("expect_fail_before") is not True:
        problems.append("expect_fail_before is not true")
    if not solution:
        problems.append("no solution files")

    visible_cmd = meta.get("visible_command") or ["python", "-m", "pytest", "-q", "tests/"]
    visible_before = meta.get("visible_before", "pass")

    with tempfile.TemporaryDirectory(prefix=f"{task_id}-") as tmp:
        tmp = Path(tmp)

        # (a) untouched repo + hidden files: the check must fail.
        a = tmp / "a"
        write_files(a, repo)
        write_files(a, hidden)
        code, secs, out = run(command, a, python)
        if code == 0:
            problems.append("(a) check passes on the untouched repository")
        print(f"  (a) untouched + hidden: exit {code} in {secs:.1f}s")

        # (b) repo + solution + hidden files: the check must pass, in budget.
        b = tmp / "b"
        write_files(b, repo)
        write_files(b, solution)
        write_files(b, hidden)
        code, secs, out = run(command, b, python)
        if code != 0:
            problems.append("(b) check fails with the reference solution:\n" + tail(out))
        if secs > BUDGET_SECONDS:
            problems.append(f"(b) check took {secs:.1f}s, over {BUDGET_SECONDS:.0f}s")
        print(f"  (b) solution + hidden: exit {code} in {secs:.1f}s :: {tail(out, 1)}")

        # (c) visible tests: as the prompt implies before, passing after.
        c = tmp / "c"
        write_files(c, repo)
        code, secs, out = run(visible_cmd, c, python)
        got = "pass" if code == 0 else "fail"
        if got != visible_before:
            problems.append(f"(c) visible tests {got} on the untouched repo, expected "
                            f"{visible_before}:\n" + tail(out))
        print(f"  (c) visible, untouched: {got} (expected {visible_before}) in {secs:.1f}s")
        d = tmp / "d"
        write_files(d, repo)
        write_files(d, solution)
        code, secs, out = run(visible_cmd, d, python)
        if code != 0:
            problems.append("(c) visible tests fail with the reference solution:\n" + tail(out))
        print(f"  (c) visible, solution: {'pass' if code == 0 else 'fail'} in {secs:.1f}s")

        # Extra: each named partial patch (validate.partials) must still fail.
        for partial in meta.get("partials") or []:
            p = tmp / f"p-{partial}"
            write_files(p, repo)
            write_files(p, read_tree(src / "partials" / partial))
            write_files(p, hidden)
            code, secs, out = run(command, p, python)
            if code == 0:
                problems.append(f"(trap) partial patch {partial!r} passes the check")
            print(f"  (trap) partial {partial}: exit {code} in {secs:.1f}s")
    return problems


def main(argv: list[str]) -> int:
    python = ensure_venv()
    paths = sorted(OUT.glob("*.yaml"))
    if argv:
        paths = [p for p in paths if p.stem in argv]
    if not paths:
        print("no built tasks; run build_tasks.py first", file=sys.stderr)
        return 2
    failures = 0
    for path in paths:
        print(path.stem)
        problems = validate(path, python)
        for problem in problems:
            print(f"  VIOLATION: {problem}")
        failures += bool(problems)
    print(f"{len(paths) - failures}/{len(paths)} tasks valid")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
