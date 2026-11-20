"""GPT-6.2 Astra and Sol admission run. Live modes spend quota; --mode plan is offline.

Set JEV_ROUTER_UPSTREAM and UPSTREAM_API_KEY. Replies stay in the git-ignored
evals/.cache/gpt62-2026-11-19/, one file per cell, so a resume never pays twice.
Every HTTP attempt is appended to wire-attempts.json before it is sent, and the
run refuses to pass the plan's ceiling. The rules it follows are in plan.json.

    run.py --mode plan     # offline: cell counts
    run.py --mode probe    # one arithmetic question per model string
    run.py --mode run      # the benchmark cells
    run.py --mode judge    # the judge on the hard cases without checks
"""

import argparse
import hashlib
import json
import os
import random
import sys
import time
from pathlib import Path

import httpx
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "evals"), str(ROOT / "src"), str(HERE.parent / "2026-10-27-deepseek-rerun")]
import admission as A  # noqa: E402
import run_rerun as transport  # noqa: E402
from common import load_cases  # noqa: E402
from run_outcomes import JUDGE_SYSTEM, parse_judgement  # noqa: E402

PLAN = json.loads((HERE / "plan.json").read_text())
CACHE = ROOT / "evals/.cache/gpt62-2026-11-19"
LEDGER = HERE / "wire-attempts.json"
RETRYABLE = (None, 429, 500, 502, 503, 504, 529)
PROBE = "A bat and ball cost $1.10. The bat costs $1.00 more than the ball. What does the ball cost? Answer with the amount only."
PROBE_MODELS = [
    "gpt-6.2-astra(low)", "gpt-6.2-astra(medium)", "gpt-6.2-astra(high)", "gpt-6.2-astra(xhigh)",
    "gpt-6.2-sol(low)", "gpt-6.2-sol(xhigh)", "ollama/kimi-k3(medium)",
]


def cell_path(step, cid, arm, sample):
    return CACHE / f"{step}__{cid}__{arm}__{sample}.json"


def order():
    rng = random.Random(PLAN["seed"])
    out = []
    for step, spec in PLAN["steps"].items():
        for sample in range(PLAN["samples"]):
            for cid in spec["cases"]:
                arms = list(spec["arms"])
                rng.shuffle(arms)
                out += [(step, cid, arm, sample) for arm in arms]
    return out


def load_ledger():
    try:
        return json.loads(LEDGER.read_text())
    except FileNotFoundError:
        return []
    except ValueError as exc:
        raise RuntimeError("refusing to reset an unreadable spend ledger") from exc


class Wire:
    """Counts every HTTP attempt before it is sent and refuses past the ceiling."""

    def __init__(self):
        self.rows = load_ledger()
        self.key = os.environ["UPSTREAM_API_KEY"]
        transport.URL = os.environ["JEV_ROUTER_UPSTREAM"].rstrip("/") + "/v1/chat/completions"

    def send(self, client, model, messages, max_tokens, tag):
        transport.PLAN = {"max_tokens": max_tokens}
        for attempt in range(3):
            if len(self.rows) >= PLAN["wire_ceiling"]:
                raise RuntimeError("wire ceiling reached")
            row = {"attempt": len(self.rows) + 1, **tag, "model": model, "retry": attempt,
                   "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
            self.rows.append(row)
            LEDGER.write_text(json.dumps(self.rows, indent=1) + "\n")
            started = time.perf_counter()
            try:
                rec = transport.stream_once(client, self.key, model, messages)
            except httpx.TimeoutException as exc:
                rec = {"status": 200, "error": f"timeout: {type(exc).__name__}", "text": "", "finish": None}
            except (httpx.HTTPError, ValueError) as exc:
                rec = {"status": None, "error": f"{type(exc).__name__}: {exc}"[:300]}
            rec.setdefault("total_s", round(time.perf_counter() - started, 3))
            row.update(status=rec.get("status"), error=rec.get("error"), model_returned=rec.get("model_returned"),
                       total_s=rec.get("total_s"), finish=rec.get("finish"),
                       completion_tokens=rec.get("completion_tokens"))
            LEDGER.write_text(json.dumps(self.rows, indent=1) + "\n")
            if rec.get("status") == 200:
                rec["attempts"] = attempt + 1
                return rec
            if rec.get("status") not in RETRYABLE:
                raise RuntimeError(f"provider error {rec.get('status')}: {rec.get('error')}")
            # OpenAI answered launch-week overloads with retry-after near 340 s,
            # and the proxy then parks its credential; wait that out.
            time.sleep((60, 360)[attempt] if attempt < 2 else 0)
        raise RuntimeError(f"three transport failures on {model}: {rec.get('error')}")


def failed(rec):
    return bool(rec.get("error")) or rec.get("finish") == "length"


def case_messages():
    cases = {c.id: c for c in load_cases()}
    cfg = yaml.safe_load((ROOT / "evals/admission.yaml").read_text())
    wanted = [c for s in PLAN["steps"].values() for c in s["cases"] if c.startswith("img-")]
    images = A.build_images(cfg, wanted, CACHE / "images") if wanted else {}
    out = {}
    for s in PLAN["steps"].values():
        for cid in s["cases"]:
            out[cid] = images[cid]["messages"] if cid in images else A.text_messages(cases[cid])
    return out


def run_cells(wire):
    messages = case_messages()
    stopped: set[tuple[str, str]] = set()
    streak: dict[tuple[str, str], int] = {}
    with httpx.Client(timeout=PLAN["timeout_s"]) as client:
        for step, cid, arm, sample in order():
            path = cell_path(step, cid, arm, sample)
            if path.exists() or (step, arm) in stopped:
                continue
            spec = PLAN["steps"][step]
            model = spec["arms"][arm]
            rec = wire.send(client, model, messages[cid], spec["max_tokens"],
                            {"step": step, "case": cid, "arm": arm, "sample": sample})
            rec.update(step=step, case=cid, arm=arm, sample=sample, model=model)
            path.write_text(json.dumps(rec, indent=1) + "\n")
            streak[(step, arm)] = streak.get((step, arm), 0) + 1 if failed(rec) else 0
            print(f"{step:8} {cid:40} {arm:15} s{sample} {rec['total_s']:7.2f}s "
                  f"tok={rec.get('completion_tokens')} {rec.get('model_returned')} "
                  f"{rec.get('error') or ''}{' LENGTH' if rec.get('finish') == 'length' else ''}", flush=True)
            if streak[(step, arm)] >= 3:
                stopped.add((step, arm))
                print(f"STOPPED ARM {arm} in {step}: three failed completions in a row", flush=True)
    return stopped


def judge_prompt(messages, rubric, reply):
    return (
        "REQUEST SENT TO THE ASSISTANT\n-----------------------------\n"
        + A.prompt_text(messages)[:14000]
        + "\n\nANSWER RETURNED\n---------------\n"
        + reply[:14000]
        + "\n\nRUBRIC\n------\n"
        + str(rubric)
    )


def run_judge(wire):
    specs = yaml.safe_load((ROOT / "evals/outcome_specs.yaml").read_text())["cases"]
    messages = case_messages()
    judge = PLAN["judge"]
    with httpx.Client(timeout=PLAN["timeout_s"]) as client:
        for step, cid, arm, sample in order():
            spec = specs.get(cid) or {}
            if spec.get("checks") or not spec.get("rubric"):
                continue
            src = cell_path(step, cid, arm, sample)
            out = CACHE / f"judge__{step}__{cid}__{arm}__{sample}.json"
            if out.exists() or not src.exists():
                continue
            rec = json.loads(src.read_text())
            if failed(rec):
                continue  # scores zero without a judge call
            body = [{"role": "system", "content": JUDGE_SYSTEM},
                    {"role": "user", "content": judge_prompt(messages[cid], spec["rubric"], rec["text"])}]
            res = wire.send(client, judge["model"], body, judge["max_tokens"],
                            {"step": "judge", "case": cid, "arm": arm, "sample": sample, "of": step})
            score, why = parse_judgement(res.get("text") or "")
            res.update(score=score, why=why, step=step, case=cid, arm=arm, sample=sample)
            out.write_text(json.dumps(res, indent=1) + "\n")
            print(f"judge {step:8} {cid:36} {arm:15} s{sample} score={score}", flush=True)


def run_probe(wire):
    msgs = [{"role": "user", "content": PROBE}]
    out = []
    with httpx.Client(timeout=PLAN["timeout_s"]) as client:
        for model in PROBE_MODELS:
            rec = wire.send(client, model, msgs, 4000, {"step": "probe", "model_probe": model})
            out.append({k: rec.get(k) for k in ("model_returned", "total_s", "first_answer_token_s",
                                                  "completion_tokens", "reasoning_chars", "finish", "error")}
                       | {"model": model, "answer": (rec.get("text") or "")[:80]})
            print(json.dumps(out[-1]), flush=True)
    (HERE / "probes.json").write_text(json.dumps(out, indent=1) + "\n")


def write_manifest(mode, stopped):
    cells = order()
    missing = [dict(step=s, case=c, arm=a, sample=n) for s, c, a, n in cells if not cell_path(s, c, a, n).exists()]
    manifest = {
        "kind": "live_admission",
        "mode": mode,
        "attempts": len(load_ledger()),
        "wire_ceiling": PLAN["wire_ceiling"],
        "cells": len(cells),
        "unfinished": missing,
        "stopped_arms": sorted(f"{s}/{a}" for s, a in stopped),
        "cache": str(CACHE.relative_to(ROOT)),
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "plan_sha256": hashlib.sha256((HERE / "plan.json").read_bytes()).hexdigest(),
    }
    (HERE / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=["plan", "probe", "run", "judge"], default="plan")
    args = parser.parse_args()
    if args.mode == "plan":
        cells = order()
        print(json.dumps({"cells": len(cells), "ceiling": PLAN["wire_ceiling"],
                          "per_step": {s: sum(1 for c in cells if c[0] == s) for s in PLAN["steps"]}}, indent=1))
        return
    CACHE.mkdir(parents=True, exist_ok=True)
    wire = Wire()
    stopped: set = set()
    try:
        if args.mode == "probe":
            run_probe(wire)
        elif args.mode == "run":
            stopped = run_cells(wire)
        else:
            run_judge(wire)
    finally:
        if args.mode != "probe":
            write_manifest(args.mode, stopped)
    print("FINISHED", len(wire.rows), "attempts in the ledger", flush=True)


if __name__ == "__main__":
    main()
