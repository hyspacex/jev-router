"""Offline tables for the Claude Code native-lane sessions. No model calls.

Reads results/sessions.jsonl (the last record per cell key wins, so a retried
`error` cell counts once) and writes measurements.md and analysis.json.

    uv run python evals/reports/2026-12-09-claude-native/analyze.py \
        --reference claude-opus-5-5:low --reference claude-fable-5-2:low

Completion is the share of non-error cells whose hidden check passed; capped
cells count as not completed, `error` cells (rate limits, API errors, runner
faults) are left out of rates and reported separately. Intervals: Wilson 95%
for single rates; 95% task-bootstrap percentiles (10,000 draws, seed 11) for
paired differences, where each task's rate is the mean over its repeats and
only tasks with a non-error cell in both arms are paired. Time and cost ratios
are taken per task (median over repeats, arm / reference) and then the median
across tasks. Cost is Claude Code's `total_cost_usd`, a list-price figure, not
what a subscription bills; capped turns leave no cost, so a capped cell's cost
is missing or partial and is excluded from cost medians.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics as S
from pathlib import Path

HERE = Path(__file__).resolve().parent
DRAWS = 10000
SEED = 11


def load(path: Path) -> list[dict]:
    last: dict[str, dict] = {}
    for line in path.read_text().splitlines():
        if line.strip():
            rec = json.loads(line)
            last[rec["key"]] = rec
    return list(last.values())


def arm_of(rec: dict) -> str:
    return f"{rec['model']}:{rec['effort']}"


def short(arm: str) -> str:
    return arm.removeprefix("claude-")


def wilson(k: int, n: int, z: float = 1.959964) -> list[float] | None:
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(max(0.0, mid - half), 4), round(min(1.0, mid + half), 4)]


def median(values) -> float | None:
    vals = [v for v in values if v is not None]
    return round(S.median(vals), 4) if vals else None


def bootstrap_mean(values: list[float]) -> list[float]:
    rng = random.Random(SEED)
    draws = sorted(S.mean(rng.choices(values, k=len(values))) for _ in range(DRAWS))
    return [round(draws[int(0.025 * DRAWS)], 4), round(draws[int(0.975 * DRAWS) - 1], 4)]


def counted(recs: list[dict]) -> list[dict]:
    return [r for r in recs if r["status"] != "error"]


def arm_summary(recs: list[dict]) -> dict:
    ok = counted(recs)
    passed = sum(r["status"] == "passed" for r in ok)
    costed = [r for r in ok if not r.get("metrics_incomplete")]
    return {
        "sessions": len(recs), "rated": len(ok), "passed": passed,
        "rate": round(passed / len(ok), 4) if ok else None, "wilson95": wilson(passed, len(ok)),
        "median_wall_s": median(r.get("wall_s") for r in ok),
        "median_cost_usd": median(r.get("total_cost_usd") for r in costed),
        "median_output_tokens": median((r.get("usage") or {}).get("output_tokens") for r in costed),
        "median_turns": median(r.get("num_turns") for r in costed),
        "capped": sum(r["status"] == "capped" for r in recs),
        "errors": sum(r["status"] == "error" for r in recs),
        "other_models": sorted({m for r in recs for m in (r.get("modelUsage") or {})} - {recs[0]["model"]}),
        "outside_refs": sum(bool(r.get("outside_refs")) for r in recs),
    }


def per_task(recs: list[dict]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for r in counted(recs):
        out.setdefault(r["task"], []).append(r)
    return {t: {"rate": S.mean(x["status"] == "passed" for x in rs),
                "wall": median(x.get("wall_s") for x in rs),
                "cost": median(x.get("total_cost_usd") for x in rs if not x.get("metrics_incomplete"))}
            for t, rs in out.items()}


def ratio(a: dict, b: dict, key: str, tasks: list[str]) -> dict:
    vals = [a[t][key] / b[t][key] for t in tasks if a[t][key] and b[t][key]]
    return {"median_ratio": median(vals), "tasks": len(vals)}


def compare(arm: dict, ref: dict) -> dict:
    tasks = sorted(set(arm) & set(ref))
    if not tasks:
        return {"tasks": 0}
    diffs = [arm[t]["rate"] - ref[t]["rate"] for t in tasks]
    return {
        "tasks": len(tasks), "rate_difference": round(S.mean(diffs), 4), "ci95": bootstrap_mean(diffs),
        "better": sum(d > 0 for d in diffs), "worse": sum(d < 0 for d in diffs), "same": sum(d == 0 for d in diffs),
        "wall_ratio": ratio(arm, ref, "wall", tasks), "cost_ratio": ratio(arm, ref, "cost", tasks),
    }


def fmt(v, spec=".2f", none="-"):
    return none if v is None else format(v, spec)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--results-dir", default=str(HERE / "results"))
    p.add_argument("--out-dir", default=str(HERE))
    p.add_argument("--reference", action="append", default=[], help="model:effort, repeatable")
    p.add_argument("--band", action="append", help="limit to these bands (repeatable)")
    args = p.parse_args()

    recs = load(Path(args.results_dir) / "sessions.jsonl")
    bands = sorted({r["band"] for r in recs if not args.band or r["band"] in args.band})
    result = {"intervals": "Wilson 95% for rates; 95% task bootstrap, 10000 draws, seed 11, for paired differences",
              "references": args.reference, "bands": {}}
    lines = ["# Claude Code native-lane measurements", "",
             "Whole `claude -p` sessions, one per task, model, effort and repeat; a cell completes when the "
             "task's hidden check exits 0. Capped cells count as not completed; error cells are excluded from "
             "rates. Rate brackets are Wilson 95%. Paired differences are by task (mean over repeats), arm minus "
             "reference, with 95% task-bootstrap brackets (10,000 draws, seed 11). Time and cost ratios are "
             "per-task medians, arm / reference, then the median over tasks. Cost is Claude Code's list-price "
             "`total_cost_usd`, not subscription billing. No multiple-comparison correction.", ""]
    for band in bands:
        brecs = [r for r in recs if r["band"] == band]
        arms = sorted({arm_of(r) for r in brecs})
        by_arm = {a: [r for r in brecs if arm_of(r) == a] for a in arms}
        summ = {a: arm_summary(by_arm[a]) for a in arms}
        tasks_by_arm = {a: per_task(by_arm[a]) for a in arms}
        out = {"arms": summ, "paired": {}, "per_task": {}}
        lines += [f"## {band}", "",
                  "| Arm | n | Completion | Wall s | Cost $ | Out tok | Turns | Cap | Err |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for a in arms:
            s = summ[a]
            ci = s["wilson95"]
            rate = f"{s['rate']:.2f} [{ci[0]:.2f}, {ci[1]:.2f}]" if ci else "-"
            lines.append(f"| {short(a)} | {s['rated']} | {rate} | {fmt(s['median_wall_s'], '.0f')} | "
                         f"{fmt(s['median_cost_usd'], '.3f')} | {fmt(s['median_output_tokens'], '.0f')} | "
                         f"{fmt(s['median_turns'], '.0f')} | {s['capped']} | {s['errors']} |")
        notes = [f"{short(a)} also used {', '.join(s['other_models'])}" for a, s in summ.items() if s["other_models"]]
        notes += [f"{short(a)}: {s['outside_refs']} cells referenced paths outside the workspace"
                  for a, s in summ.items() if s["outside_refs"]]
        lines += [""] + [f"- {n}" for n in notes] + ([""] if notes else [])
        refs = [r for r in args.reference if r in arms]
        if refs:
            lines += ["| Arm vs reference | Tasks | Difference | Better/worse | Wall ratio | Cost ratio |",
                      "|---|---|---|---|---|---|"]
            for ref in refs:
                for a in arms:
                    if a == ref:
                        continue
                    c = compare(tasks_by_arm[a], tasks_by_arm[ref])
                    out["paired"][f"{a} vs {ref}"] = c
                    if not c["tasks"]:
                        continue
                    lines.append(f"| {short(a)} vs {short(ref)} | {c['tasks']} | {c['rate_difference']:+.2f} "
                                 f"[{c['ci95'][0]:+.2f}, {c['ci95'][1]:+.2f}] | {c['better']}/{c['worse']} | "
                                 f"{fmt(c['wall_ratio']['median_ratio'])} | {fmt(c['cost_ratio']['median_ratio'])} |")
            lines.append("")
        tasks = sorted({r["task"] for r in brecs})
        lines += ["| Task | " + " | ".join(short(a) for a in arms) + " |", "|---" * (len(arms) + 1) + "|"]
        for t in tasks:
            cells = []
            for a in arms:
                rs = [r for r in by_arm[a] if r["task"] == t]
                ok = counted(rs)
                passed = sum(r["status"] == "passed" for r in ok)
                errs = len(rs) - len(ok)
                cells.append(f"{passed}/{len(ok)}" + (f" ({errs}e)" if errs else "") if rs else "-")
                out["per_task"].setdefault(t, {})[a] = {"passed": passed, "rated": len(ok), "errors": errs,
                                                        "capped": sum(r["status"] == "capped" for r in rs)}
            lines.append(f"| {t} | " + " | ".join(cells) + " |")
        lines.append("")
        result["bands"][band] = out
    outdir = Path(args.out_dir)
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "analysis.json").write_text(json.dumps(result, indent=1) + "\n")
    (outdir / "measurements.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
