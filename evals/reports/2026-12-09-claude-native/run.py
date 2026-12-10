"""Claude Code native-lane benchmark: whole `claude -p` sessions on tasks with hidden checks.

Measures Claude Code models at fixed reasoning efforts by running a headless
session per cell (task, model, effort, repeat) in a throwaway workspace, then
running the task's hidden check on a copy of the finished workspace. Live
modes spend Claude subscription quota; `--mode plan` is offline.

    uv run python evals/reports/2026-12-09-claude-native/run.py --mode plan \
        --tasks-dir evals/session_tasks --arms claude-opus-5-5:low,claude-fable-5-2:low --repeats 1
    uv run python evals/reports/2026-12-09-claude-native/run.py --mode probe   # one tiny session per model
    uv run python evals/reports/2026-12-09-claude-native/run.py --mode run --band routine \
        --tasks-dir evals/session_tasks --arms claude-opus-5-5:low,claude-fable-5-2:low --repeats 2

Results append to results/sessions.jsonl (one object per finished cell, keyed
by band/task/model/effort/repeat). A rerun with the same arguments skips cells
already recorded as passed, failed or capped, and retries `error` cells. The
5-hour, weekly and Fable-only windows are read from codexbar before cells
start (at most every 120 s, logged to results/quota.jsonl); past the stop
thresholds no new cell starts. Replies, stream logs, final workspaces and
diffs go to the git-ignored evals/.cache/claude-native-2026-12-09/.

Isolation (verified by --mode probe; see probes.json):

- `--safe-mode`: no CLAUDE.md, rules, user skills, installed plugins, hooks or
  claude.ai connectors. Built-in plugins still load (they register no hooks).
- `--setting-sources ""`: no user/project/local settings (model, env,
  permissions, additional directories, hooks).
- `--strict-mcp-config --mcp-config '{"mcpServers":{}}'`: no MCP servers.
- `--disable-slash-commands`: no skills or commands.
- `--tools Bash,Read,Edit,Write,Glob,Grep`: no web tools, no subagent tool.
- `--permission-mode bypassPermissions`: no prompts (headless fixture).
- Child environment rebuilt from an allowlist (HOME kept so the subscription
  sign-in in the keychain works), then anything matching *_API_KEY, *_TOKEN,
  TYPESAFE_*, OPENAI_*, ANTHROPIC_* dropped. CLAUDE_CODE_SHELL=/bin/bash keeps
  the user's zsh configuration out of the Bash tool; CLAUDE_ENV_FILE puts the
  private venv first on PATH inside every Bash command;
  CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 turns auto-memory off.

Hidden files never enter a session workspace. The `expect_fail_before`
preflight runs once per task in its own throwaway directory, deleted at once;
each check runs on a copy of the finished workspace with .pytest_cache and
__pycache__ removed. Nothing stops a session's Bash from reading paths outside
its workspace (this repo holds the task files), so every tool call is audited
and references to the repo are counted in `outside_refs`.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "evals"))
from run_sessions import generated_repo  # noqa: E402

CACHE = ROOT / "evals/.cache/claude-native-2026-12-09"
VENV = CACHE / "venv"
RESULTS = HERE / "results"
SESSIONS = RESULTS / "sessions.jsonl"
QUOTA = RESULTS / "quota.jsonl"
PREFLIGHT = RESULTS / "preflight.jsonl"


def set_results(folder: Path) -> None:
    global RESULTS, SESSIONS, QUOTA, PREFLIGHT
    RESULTS = folder
    SESSIONS, QUOTA, PREFLIGHT = folder / "sessions.jsonl", folder / "quota.jsonl", folder / "preflight.jsonl"

TOOLS = "Bash,Read,Edit,Write,Glob,Grep"
EFFORTS = ("low", "medium", "high", "xhigh", "max")
TERMINAL = ("passed", "failed", "capped")
CHECK_TIMEOUT = 180
QUOTA_EVERY = 120
FABLE_WINDOW = "claude-weekly-scoped-fable"
SECRET = re.compile(r"(_API_KEY|_TOKEN)$|^(TYPESAFE_|OPENAI_|ANTHROPIC_)")
ENV_KEEP = ("HOME", "USER", "LOGNAME", "TMPDIR", "LANG", "__CF_USER_TEXT_ENCODING", "SECURITYSESSIONID")
INFRA_ERROR = ("API Error", "Claude AI usage limit", "You've hit your", "Credit balance", "Request timed out")
OUTSIDE = (str(ROOT), "jev-router", "session_tasks", "tasks_src", "/.claude/")

PRINT_LOCK = threading.Lock()
FILE_LOCK = threading.Lock()


# --- tasks and cells ------------------------------------------------------

def load_tasks(dirs: list[str]) -> list[dict]:
    tasks, seen = [], set()
    for d in dirs:
        folder = (ROOT / d) if not Path(d).is_absolute() else Path(d)
        for path in sorted(folder.glob("*.yaml")):
            spec = yaml.safe_load(path.read_text())
            if not isinstance(spec, dict) or "id" not in spec:
                continue
            if spec["id"] in seen:
                raise SystemExit(f"duplicate task id {spec['id']!r} in {path}")
            seen.add(spec["id"])
            spec["_path"] = str(path.relative_to(ROOT) if path.is_relative_to(ROOT) else path)
            spec["_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            tasks.append(spec)
    return tasks


def parse_arms(text: str) -> list[tuple[str, str]]:
    arms = []
    for item in filter(None, (s.strip() for s in text.split(","))):
        model, _, effort = item.rpartition(":")
        if not model or effort not in EFFORTS:
            raise SystemExit(f"bad arm {item!r}: want model:effort with effort in {EFFORTS}")
        arms.append((model, effort))
    return arms


def cell_key(band, task_id, model, effort, repeat) -> str:
    return f"{band}/{task_id}/{model}/{effort}/r{repeat}"


def order(tasks, arms, repeats, seed) -> list[tuple[dict, str, str, int]]:
    """Seeded shuffle within each repeat, so arms interleave and repeat 0 finishes first."""
    rng = random.Random(seed)
    out = []
    for repeat in range(repeats):
        block = [(t, m, e, repeat) for t in tasks for m, e in arms]
        rng.shuffle(block)
        out += block
    return out


def recorded() -> dict[str, dict]:
    out = {}
    if SESSIONS.exists():
        for line in SESSIONS.read_text().splitlines():
            if line.strip():
                rec = json.loads(line)
                out[rec["key"]] = rec
    return out


def append(path: Path, rec: dict) -> None:
    with FILE_LOCK:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as fh:
            fh.write(json.dumps(rec) + "\n")


def say(text: str) -> None:
    with PRINT_LOCK:
        print(text, flush=True)


# --- workspaces and checks ------------------------------------------------

def repo_files(task: dict) -> dict[str, str]:
    repo = task.get("repo") or {}
    if repo.get("git"):
        raise ValueError("repo.git is not supported by this runner")
    files = dict(repo.get("files") or {})
    if repo.get("generated"):
        files.update(generated_repo(repo["generated"]))
    return files


def write_files(root: Path, files: dict[str, str]) -> None:
    for name, body in files.items():
        path = (root / name).resolve()
        if not path.is_relative_to(root.resolve()):
            raise ValueError(f"file escapes the workspace: {name}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)


def materialise(task: dict, root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    write_files(root, repo_files(task))
    # Packages, so `python -m pytest` can import `src.*` from the root (as run_sessions.py does).
    for package in ("src", "tests"):
        folder = root / package
        if folder.is_dir() and not (folder / "__init__.py").exists():
            (folder / "__init__.py").write_text("")


def ensure_venv() -> None:
    if (VENV / "bin/python").exists():
        if subprocess.run([str(VENV / "bin/python"), "-c", "import pytest"], capture_output=True).returncode == 0:
            return
    uv = shutil.which("uv") or "uv"
    subprocess.run([uv, "venv", "-q", "--allow-existing", "--python", "3.13", str(VENV)], check=True)
    subprocess.run([uv, "pip", "install", "-q", "--python", str(VENV / "bin/python"), "pytest"], check=True)


def env_file() -> Path:
    path = CACHE / "session-env.sh"
    body = (
        "# Sourced by Claude Code before every Bash command (CLAUDE_ENV_FILE).\n"
        f'export VIRTUAL_ENV="{VENV}"\n'
        f'export PATH="{VENV}/bin:$PATH"\n'
        "for v in $(env | cut -d= -f1 | grep -E '(_API_KEY|_TOKEN)$|^(TYPESAFE_|OPENAI_|ANTHROPIC_)'); do unset \"$v\"; done\n"
    )
    if not path.exists() or path.read_text() != body:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)
    return path


def base_env() -> dict[str, str]:
    env = {k: os.environ[k] for k in ENV_KEEP if k in os.environ}
    env["PATH"] = f"{VENV}/bin:" + os.environ.get("PATH", "/usr/bin:/bin")
    env.setdefault("LANG", "en_US.UTF-8")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return {k: v for k, v in env.items() if not SECRET.search(k)}


def session_env() -> dict[str, str]:
    env = base_env()
    env.update({
        "SHELL": "/bin/bash",
        "CLAUDE_CODE_SHELL": "/bin/bash",
        "CLAUDE_ENV_FILE": str(env_file()),
        "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
        "DISABLE_TELEMETRY": "1",
        "DISABLE_ERROR_REPORTING": "1",
        "DISABLE_AUTOUPDATER": "1",
    })
    return {k: v for k, v in env.items() if not SECRET.search(k)}


def run_check(task: dict, root: Path) -> tuple[int | None, str]:
    env = base_env() | {"PYTHONPATH": str(root)}
    try:
        proc = subprocess.run(task["check"]["command"], cwd=root, env=env, capture_output=True,
                              text=True, timeout=CHECK_TIMEOUT, start_new_session=True)
        out, code = proc.stdout + proc.stderr, proc.returncode
    except subprocess.TimeoutExpired as exc:
        out = (exc.stdout or "") + (exc.stderr or "") if isinstance(exc.stdout, str) else ""
        out, code = out + f"\n[check timed out after {CHECK_TIMEOUT}s]", None
    except OSError as exc:
        out, code = f"[check could not start: {exc}]", None
    return code, "\n".join(out.splitlines()[-30:])


def scrub_caches(root: Path) -> None:
    for pattern in (".pytest_cache", "__pycache__"):
        for path in sorted(root.rglob(pattern), reverse=True):
            if path.is_dir():
                shutil.rmtree(path, ignore_errors=True)


def preflight(task: dict, band: str) -> dict:
    """Run the check on the untouched repo in its own throwaway directory, never a session's."""
    rec = {"at": now(), "band": band, "task": task["id"], "path": task["_path"]}
    check = task.get("check") or {}
    if not check.get("expect_fail_before"):
        return rec | {"broken": False, "ran": False}
    scratch = Path(tempfile.mkdtemp(prefix="cn-pre-"))
    try:
        materialise(task, scratch)
        write_files(scratch, check.get("hidden_files") or {})
        code, tail = run_check(task, scratch)
    except (ValueError, OSError) as exc:
        code, tail = None, f"[preflight failed: {exc}]"
        return rec | {"broken": True, "ran": False, "exit": code, "tail": tail}
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return rec | {"broken": code == 0, "ran": True, "exit": code, "tail": tail}


def workspace_diff(task: dict, root: Path) -> str:
    before = repo_files(task)
    after = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if path.is_file() and not any(p in (".pytest_cache", "__pycache__") for p in path.parts):
            try:
                after[rel] = path.read_text()
            except (UnicodeDecodeError, OSError):
                after[rel] = "<binary>\n"
    chunks = []
    for name in sorted(set(before) | set(after)):
        a, b = before.get(name), after.get(name)
        if a == b:
            continue
        chunks += difflib.unified_diff((a or "").splitlines(True), (b or "").splitlines(True),
                                       f"a/{name}" if a is not None else "/dev/null",
                                       f"b/{name}" if b is not None else "/dev/null")
    return "".join(chunks)


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


# --- one claude -p invocation ---------------------------------------------

def claude_cmd(claude: str, model: str, effort: str, session: str, resume: bool) -> list[str]:
    return [
        claude, "-p", "--model", model, "--effort", effort,
        "--output-format", "stream-json", "--verbose",
        "--safe-mode", "--setting-sources", "",
        "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}',
        "--disable-slash-commands", "--tools", TOOLS,
        "--permission-mode", "bypassPermissions",
        *(["--resume", session] if resume else ["--session-id", session]),
    ]


def parse_stream(path: Path) -> dict:
    init, result, tools, outside, limits, models = None, None, {}, [], [], set()
    texts = []
    for line in path.read_text(errors="replace").splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        kind = ev.get("type")
        if kind == "system" and ev.get("subtype") == "init" and init is None:
            init = ev
        elif kind == "result":
            result = ev
        elif kind == "rate_limit_event":
            limits.append(ev.get("rate_limit_info") or {})
        elif kind in ("assistant", "user"):
            if kind == "assistant" and (ev.get("message") or {}).get("model"):
                models.add(ev["message"]["model"])
            for block in (ev.get("message") or {}).get("content") or []:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "tool_use":
                    tools[block.get("name")] = tools.get(block.get("name"), 0) + 1
                    blob = json.dumps(block.get("input"))
                    outside += [s for s in OUTSIDE if s in blob]
                elif block.get("type") == "tool_result":
                    content = block.get("content")
                    texts.append(content if isinstance(content, str) else json.dumps(content))
    return {"init": init, "result": result, "tool_calls": tools, "outside": outside, "tool_results": texts,
            "rate_limits": limits, "models": sorted(models)}


def invoke(claude, cwd, model, effort, session, resume, prompt, wall, log: Path) -> dict:
    cmd = claude_cmd(claude, model, effort, session, resume)
    started = time.perf_counter()
    capped = False
    with log.open("w") as out, log.with_suffix(".stderr").open("w") as err:
        proc = subprocess.Popen(cmd, cwd=cwd, env=session_env(), stdin=subprocess.PIPE, stdout=out,
                                stderr=err, text=True, start_new_session=True)
        try:
            proc.stdin.write(prompt)
            proc.stdin.close()
        except BrokenPipeError:
            pass
        try:
            proc.wait(timeout=wall)
        except subprocess.TimeoutExpired:
            capped = True
            for sig, grace in ((signal.SIGTERM, 10), (signal.SIGKILL, 10)):
                try:
                    os.killpg(proc.pid, sig)
                except ProcessLookupError:
                    break
                try:
                    proc.wait(timeout=grace)
                    break
                except subprocess.TimeoutExpired:
                    continue
    parsed = parse_stream(log)
    parsed.update(wall_s=round(time.perf_counter() - started, 3), capped=capped, exit=proc.returncode,
                  stderr=log.with_suffix(".stderr").read_text(errors="replace")[-2000:])
    return parsed


def infra_error(turn: dict) -> str | None:
    res = turn["result"]
    if turn["capped"]:
        return None
    if res is None:
        return f"no result event (exit {turn['exit']}): {turn['stderr'][-300:]}".strip()
    text = str(res.get("result") or "")
    if res.get("is_error") or res.get("subtype") != "success" or text.startswith(INFRA_ERROR):
        errs = res.get("errors") or []
        return f"{res.get('subtype')}: {text[:300] or errs}"
    return None


def add_counts(total: dict, part: dict | None) -> dict:
    for k, v in (part or {}).items():
        if isinstance(v, bool):
            continue
        if isinstance(v, (int, float)):
            total[k] = round(total.get(k, 0) + v, 6)
        elif isinstance(v, dict):
            total[k] = add_counts(total.get(k) or {}, v)
    return total


def init_facts(init: dict | None) -> dict | None:
    if not init:
        return None
    keys = ("model", "tools", "mcp_servers", "plugins", "skills", "slash_commands", "agents",
            "permissionMode", "apiKeySource", "claude_code_version", "output_style", "memory_paths")
    return {k: init.get(k) for k in keys if k in init}


# --- one cell ---------------------------------------------------------------

def run_cell(ctx: dict, task: dict, model: str, effort: str, repeat: int) -> dict:
    key = cell_key(ctx["band"], task["id"], model, effort, repeat)
    slug = key.replace("/", "__")
    store = CACHE / "replies" / slug
    attempt = len(list(store.glob("attempt-*"))) if store.exists() else 0
    store = store / f"attempt-{attempt}"
    store.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="cn-ws-", dir=ctx["base"]))
    ws = work / "repo"
    materialise(task, ws)
    session = str(uuid.uuid4())
    prompts = [task["prompt"], *(task.get("turns") or [])]
    turns, wall, error, capped = [], 0.0, None, False
    started_at = now()
    for i, text in enumerate(prompts):
        t = invoke(ctx["claude"], ws, model, effort, session, i > 0, text, ctx["wall"], store / f"turn{i}.jsonl")
        wall += t["wall_s"]
        turns.append(t)
        capped, error = t["capped"], infra_error(t)
        if capped or error:
            break
    results = [t["result"] for t in turns if t["result"]]
    (store / "results.json").write_text(json.dumps(results, indent=1) + "\n")
    (store / "reply.txt").write_text("\n\n---- next turn ----\n\n".join(str(r.get("result") or "") for r in results))
    diff = workspace_diff(task, ws)
    (store / "workspace.diff").write_text(diff)
    shutil.copytree(ws, store / "workspace", ignore=shutil.ignore_patterns(".pytest_cache", "__pycache__"),
                    dirs_exist_ok=True)

    check_exit, check_tail = None, None
    if not error:
        check_dir = Path(tempfile.mkdtemp(prefix="cn-chk-"))
        try:
            shutil.copytree(ws, check_dir / "repo")
            scrub_caches(check_dir / "repo")
            write_files(check_dir / "repo", task["check"].get("hidden_files") or {})
            check_exit, check_tail = run_check(task, check_dir / "repo")
        finally:
            shutil.rmtree(check_dir, ignore_errors=True)
    shutil.rmtree(work, ignore_errors=True)

    status = "error" if error else "capped" if capped else "passed" if check_exit == 0 else "failed"
    usage: dict = {}
    model_usage: dict = {}
    # Under --resume, total_cost_usd, modelUsage and duration_api_ms are cumulative for the session;
    # usage, num_turns and duration_ms are per invocation (checked in the 2026-12-09 smoke run).
    for r in results:
        add_counts(usage, {k: (r.get("usage") or {}).get(k) or 0 for k in
                           ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")})
        add_counts(model_usage, r.get("model_usage_since_last_result"))
    if not all("model_usage_since_last_result" in r for r in results):
        model_usage = (results[-1].get("modelUsage") or {}) if results else {}
    last = results[-1] if results else {}
    tool_calls: dict = {}
    for t in turns:
        add_counts(tool_calls, t["tool_calls"])
    first_init = next((t["init"] for t in turns if t["init"]), None)
    return {
        "key": key, "task": task["id"], "family": task.get("family"), "band": ctx["band"],
        "model": model, "effort": effort, "repeat": repeat, "status": status,
        "check_exit": check_exit, "check_tail": check_tail, "error": error,
        "wall_s": round(wall, 3), "turns_sent": len(turns), "turns_planned": len(prompts),
        "duration_ms": sum(r.get("duration_ms") or 0 for r in results),
        "duration_api_ms": last.get("duration_api_ms"),
        "num_turns": sum(r.get("num_turns") or 0 for r in results),
        "total_cost_usd": last.get("total_cost_usd"),
        # A turn killed at the wall cap leaves no result event, so its tokens and cost are missing.
        "metrics_incomplete": len(results) < len(turns),
        "usage": usage, "modelUsage": model_usage,
        "per_turn": [{k: (r or {}).get(k) for k in ("subtype", "is_error", "duration_ms", "duration_api_ms",
                                                    "num_turns", "total_cost_usd")} | {"wall_s": t["wall_s"],
                                                    "capped": t["capped"], "exit": t["exit"]}
                     for t, r in ((t, t["result"]) for t in turns)],
        "session_id": session,
        "result_session_ids": sorted({r.get("session_id") for r in results if r.get("session_id")}),
        "is_error": any(bool(r.get("is_error")) for r in results),
        "subtype": results[-1].get("subtype") if results else None,
        "cli_version": (first_init or {}).get("claude_code_version") or ctx["cli_version"],
        "init": init_facts(first_init),
        "tool_calls": tool_calls,
        "stream_models": sorted({m for t in turns for m in t["models"]}),
        "thinking_tokens": sum(((r.get("usage") or {}).get("output_tokens_details") or {}).get("thinking_tokens") or 0
                               for r in results),
        "subagents_spawned": max([(r.get("subagent_stats") or {}).get("spawned") or 0 for r in results] or [0]),
        "terminal_reason": results[-1].get("terminal_reason") if results else None,
        "api_error_status": next((r.get("api_error_status") for r in results if r.get("api_error_status")), None),
        "rate_limit_last": next((t["rate_limits"][-1] for t in reversed(turns) if t["rate_limits"]), None),
        "outside_refs": sorted({s for t in turns for s in t["outside"]}),
        "task_path": task["_path"], "task_sha256": task["_sha256"], "seed": ctx["seed"],
        "wall_cap_s": ctx["wall"], "started_at": started_at, "finished_at": now(),
        "cache": str(store.relative_to(ROOT)),
    }


# --- quota guard ------------------------------------------------------------

class Quota:
    def __init__(self, args):
        self.args = args
        self.lock = threading.Lock()
        self.last = 0.0
        self.snap: dict | None = None
        self.stopped: str | None = None
        self.fable_noted = False

    def refresh(self) -> None:
        row = {"at": now()}
        try:
            proc = subprocess.run(["codexbar", "usage", "--provider", "claude", "--json-only"],
                                  capture_output=True, text=True, timeout=30)
            data = json.loads(proc.stdout)
            usage = (data[0] if isinstance(data, list) else data)["usage"]
            row |= {"ok": True, "session_pct": (usage.get("primary") or {}).get("usedPercent"),
                    "weekly_pct": (usage.get("secondary") or {}).get("usedPercent"),
                    "extra": [{"id": w.get("id"), "usedPercent": (w.get("window") or {}).get("usedPercent")}
                              for w in usage.get("extraRateWindows") or []]}
            self.snap = row
        except (subprocess.SubprocessError, OSError, ValueError, KeyError, IndexError, TypeError) as exc:
            row |= {"ok": False, "error": f"{type(exc).__name__}: {exc}"[:300]}
            say(f"quota: codexbar failed ({row['error']}); continuing")
        append(QUOTA, row)

    def allow(self, model: str) -> bool:
        with self.lock:
            if self.stopped:
                return False
            if time.monotonic() - self.last >= QUOTA_EVERY or self.last == 0.0:
                self.last = time.monotonic()
                self.refresh()
            s = self.snap or {}
            if (s.get("session_pct") or 0) > self.args.stop_session_pct:
                self.stopped = f"5-hour window at {s['session_pct']}% > {self.args.stop_session_pct}%"
            elif (s.get("weekly_pct") or 0) > self.args.stop_weekly_pct:
                self.stopped = f"weekly window at {s['weekly_pct']}% > {self.args.stop_weekly_pct}%"
            if self.stopped:
                say(f"QUOTA STOP: {self.stopped}; no new cells will start")
                return False
            fable = next((w["usedPercent"] for w in s.get("extra") or [] if w["id"] == FABLE_WINDOW), None)
            if "fable" in model and (fable or 0) > self.args.stop_fable_pct:
                if not self.fable_noted:
                    self.fable_noted = True
                    say(f"QUOTA: Fable window at {fable}% > {self.args.stop_fable_pct}%; skipping Fable cells")
                return False
            return True


# --- modes ------------------------------------------------------------------

def cli_version(claude: str) -> str:
    try:
        return subprocess.run([claude, "--version"], capture_output=True, text=True, timeout=30).stdout.strip()
    except (subprocess.SubprocessError, OSError):
        return "unknown"


def selected(args) -> tuple[list[dict], list[tuple[str, str]]]:
    tasks = load_tasks(args.tasks_dir or ["evals/session_tasks"])
    if args.only_tasks:
        want = {s.strip() for s in args.only_tasks.split(",") if s.strip()}
        missing = want - {t["id"] for t in tasks}
        if missing:
            raise SystemExit(f"unknown task ids: {sorted(missing)}")
        tasks = [t for t in tasks if t["id"] in want]
    if not args.arms:
        raise SystemExit("--arms is required")
    return tasks, parse_arms(args.arms)


def mode_plan(args) -> None:
    tasks, arms = selected(args)
    cells = order(tasks, arms, args.repeats, args.seed)
    done = recorded()
    pending = 0
    for t, m, e, r in cells:
        key = cell_key(args.band, t["id"], m, e, r)
        state = (done.get(key) or {}).get("status")
        pending += state not in TERMINAL
        print(f"{key:70} {state or 'pending'}")
    print(json.dumps({"band": args.band, "tasks": len(tasks), "arms": [f"{m}:{e}" for m, e in arms],
                      "repeats": args.repeats, "cells": len(cells), "pending": pending,
                      "per_arm": {f"{m}:{e}": len(tasks) * args.repeats for m, e in arms}}, indent=1))


def mode_run(args) -> None:
    tasks, arms = selected(args)
    ensure_venv()
    claude = shutil.which("claude") or "claude"
    ctx = {"band": args.band, "wall": args.wall_seconds, "seed": args.seed, "claude": claude,
           "cli_version": cli_version(claude), "base": tempfile.mkdtemp(prefix="claude-native-")}
    broken = {}
    for task in tasks:
        try:
            repo_files(task)
        except ValueError as exc:
            broken[task["id"]] = str(exc)
            continue
        pre = preflight(task, args.band)
        append(PREFLIGHT, pre)
        if pre["broken"]:
            broken[task["id"]] = f"check passes before any work (exit {pre.get('exit')})"
    for tid, why in broken.items():
        say(f"BROKEN {tid}: {why}; its cells are skipped")
    done = recorded()
    cells = [c for c in order(tasks, arms, args.repeats, args.seed)
             if c[0]["id"] not in broken
             and (done.get(cell_key(args.band, c[0]["id"], c[1], c[2], c[3])) or {}).get("status") not in TERMINAL]
    say(f"{len(cells)} cells to run, concurrency {args.concurrency}, {ctx['cli_version']}, base {ctx['base']}")
    quota = Quota(args)
    counts = {"finished": 0, "skipped": 0}

    def work(cell):
        task, model, effort, repeat = cell
        if not quota.allow(model):
            with PRINT_LOCK:
                counts["skipped"] += 1
            return
        try:
            rec = run_cell(ctx, task, model, effort, repeat)
        except Exception as exc:  # noqa: BLE001 - one broken cell must not stop the band
            rec = {"key": cell_key(args.band, task["id"], model, effort, repeat), "task": task["id"],
                   "family": task.get("family"), "band": args.band, "model": model, "effort": effort,
                   "repeat": repeat, "status": "error", "error": f"runner: {type(exc).__name__}: {exc}"[:500],
                   "finished_at": now()}
        append(SESSIONS, rec)
        with PRINT_LOCK:
            counts["finished"] += 1
            n = counts["finished"]
        say(f"[{n}/{len(cells)}] {rec['status']:7} {rec['key']:62} "
            f"{rec.get('wall_s', 0):7.1f}s ${rec.get('total_cost_usd') or 0:.3f} "
            f"out={(rec.get('usage') or {}).get('output_tokens', '-')} turns={rec.get('num_turns', '-')} "
            f"{(rec.get('error') or '')[:80]}{' OUTSIDE=' + ','.join(rec['outside_refs']) if rec.get('outside_refs') else ''}")

    try:
        with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as pool:
            list(pool.map(work, cells))
    finally:
        shutil.rmtree(ctx["base"], ignore_errors=True)
        write_manifest(args, tasks, arms, ctx, broken, quota)
    say(f"FINISHED {counts['finished']} cells, {counts['skipped']} not started"
        f"{' (quota stop: ' + quota.stopped + ')' if quota.stopped else ''}")


def write_manifest(args, tasks, arms, ctx, broken, quota) -> None:
    done = recorded()
    cells = order(tasks, arms, args.repeats, args.seed)
    keys = [cell_key(args.band, t["id"], m, e, r) for t, m, e, r in cells]
    manifest = {
        "kind": "claude_native_sessions", "band": args.band, "written": now(),
        "cli_version": ctx["cli_version"], "arms": [f"{m}:{e}" for m, e in arms], "repeats": args.repeats,
        "seed": args.seed, "wall_seconds": args.wall_seconds, "concurrency": args.concurrency,
        "tasks": {t["id"]: {"path": t["_path"], "sha256": t["_sha256"]} for t in tasks},
        "broken_tasks": broken, "cells": len(keys),
        "status": {s: sum((done.get(k) or {}).get("status") == s for k in keys) for s in (*TERMINAL, "error")},
        "unfinished": [k for k in keys if (done.get(k) or {}).get("status") not in TERMINAL],
        "quota_stop": quota.stopped, "stop_thresholds": {"session": args.stop_session_pct,
                                                          "weekly": args.stop_weekly_pct, "fable": args.stop_fable_pct},
        "isolation_flags": claude_cmd("claude", "<model>", "<effort>", "<uuid>", False)[1:],
        "cache": str(CACHE.relative_to(ROOT)),
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    (RESULTS / f"manifest-{args.band}.json").write_text(json.dumps(manifest, indent=1) + "\n")


PROBE_PROMPT = """This is an environment check; do not do anything else.
1. Run exactly this with the Bash tool:
   command -v python; python -c "import sys, pytest; print(sys.executable, pytest.__version__)"; echo "shell=$0 $BASH_VERSION $ZSH_VERSION"; env | cut -d= -f1 | sort | tr '\\n' ' '
2. Reply with three lines and nothing else:
   BASH: <the command output, verbatim, on one line>
   MEMORY: <paths of any CLAUDE.md, rules, AGENTS.md or memory files whose contents were given to you, or NONE>
   TOOLS: <the names of every tool you can call, comma-separated>"""


def mode_probe(args) -> None:
    ensure_venv()
    claude = shutil.which("claude") or "claude"
    version = cli_version(claude)
    base = Path(tempfile.mkdtemp(prefix="claude-native-probe-"))
    out = []
    try:
        for model in [m.strip() for m in args.models.split(",") if m.strip()]:
            ws = base / model / "repo"
            ws.mkdir(parents=True)
            (ws / "hello.py").write_text("print('hello')\n")
            store = CACHE / "probes" / model
            store.mkdir(parents=True, exist_ok=True)
            t = invoke(claude, ws, model, args.probe_effort, str(uuid.uuid4()), False, PROBE_PROMPT,
                       args.wall_seconds, store / "turn0.jsonl")
            res = t["result"] or {}
            bash_out = " ".join(t["tool_results"])
            names = set(re.findall(r"\b[A-Z][A-Z0-9_]{2,}\b", bash_out))
            rec = {
                "model_requested": model, "effort": args.probe_effort, "cli_version": version,
                "init": init_facts(t["init"]), "tool_calls": t["tool_calls"],
                "reply": str(res.get("result") or "")[:3000],
                "bash_output": bash_out[:4000],
                "secret_env_in_bash": sorted(n for n in names if SECRET.search(n)),
                "claude_env_in_bash": sorted(n for n in names if n.startswith(("CLAUDE", "T3CODE"))),
                "modelUsage": res.get("modelUsage"), "usage": res.get("usage"),
                "total_cost_usd": res.get("total_cost_usd"), "duration_ms": res.get("duration_ms"),
                "num_turns": res.get("num_turns"), "subtype": res.get("subtype"), "is_error": res.get("is_error"),
                "wall_s": t["wall_s"], "capped": t["capped"], "exit": t["exit"], "error": infra_error(t),
                "outside_refs": t["outside"], "isolation_flags": claude_cmd("claude", model, args.probe_effort, "<uuid>", False)[1:],
                "session_env_names": sorted(session_env()),
            }
            out.append(rec)
            say(json.dumps({k: rec[k] for k in ("model_requested", "subtype", "wall_s", "total_cost_usd", "error")}))
    finally:
        shutil.rmtree(base, ignore_errors=True)
    (HERE / "probes.json").write_text(json.dumps(out, indent=1) + "\n")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--mode", choices=["plan", "probe", "run"], default="plan")
    p.add_argument("--tasks-dir", action="append", help="repeatable; default evals/session_tasks")
    p.add_argument("--band", default="routine")
    p.add_argument("--arms", help="comma list of model:effort")
    p.add_argument("--repeats", type=int, default=1)
    p.add_argument("--concurrency", type=int, default=3)
    p.add_argument("--wall-seconds", type=int, default=600, help="per-turn wall cap")
    p.add_argument("--only-tasks", help="comma list of task ids")
    p.add_argument("--seed", type=int, default=11)
    p.add_argument("--stop-session-pct", type=float, default=80)
    p.add_argument("--stop-weekly-pct", type=float, default=40)
    p.add_argument("--stop-fable-pct", type=float, default=50)
    p.add_argument("--models", default="claude-opus-5-5,claude-fable-5-2", help="probe mode only")
    p.add_argument("--probe-effort", default="low", choices=EFFORTS)
    p.add_argument("--results-dir", help="default: results/ next to this file (smoke tests point elsewhere)")
    args = p.parse_args()
    if args.results_dir:
        set_results(Path(args.results_dir).resolve())
    {"plan": mode_plan, "probe": mode_probe, "run": mode_run}[args.mode](args)


if __name__ == "__main__":
    main()
