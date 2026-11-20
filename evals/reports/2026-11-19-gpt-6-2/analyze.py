"""Offline scores and paired intervals for the GPT-6.2 admission run. No provider calls."""

import json
import random
import statistics as S
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "evals"), str(ROOT / "src")]
from checks import run_checks  # noqa: E402

PLAN = json.loads((HERE / "plan.json").read_text())
CACHE = ROOT / "evals/.cache/gpt62-2026-11-19"
DRAWS = 10000

# (candidate, reference) per step. The first pair in each step is the decision pair.
PAIRS = {
    "moderate": [("sol62-low", "glm"), ("sol62-low", "sol61-low"), ("sol61-low", "glm"),
                 ("astra62-medium", "astra6-medium"), ("astra6-medium", "glm"), ("astra62-medium", "glm")],
    "faithful": [("astra62-medium", "astra6-medium")],
    "vision": [("astra62-medium", "astra6-medium")],
    "hard": [("astra62-high", "astra6-high"), ("sol62-xhigh", "astra6-high"), ("sol62-xhigh", "astra62-high")],
    "hardest": [("astra62-xhigh", "astra6-xhigh")],
}


def bootstrap(values, statistic=S.mean):
    rng = random.Random(11)
    draws = sorted(statistic(rng.choices(values, k=len(values))) for _ in range(DRAWS))
    return [round(draws[250], 4), round(draws[9750], 4)]


def compare(left, right):
    diffs = [a - b for a, b in zip(left, right, strict=True)]
    observed = S.mean(diffs)
    centred = [d - observed for d in diffs]
    rng = random.Random(11)
    hits = sum(abs(S.mean(rng.choices(centred, k=len(centred)))) >= abs(observed) for _ in range(DRAWS))
    return {"cases": len(diffs), "difference": round(observed, 4), "ci95": bootstrap(diffs),
            "paired_centred_bootstrap_p": round((hits + 1) / (DRAWS + 1), 4)}


def specs():
    out = dict(yaml.safe_load((ROOT / "evals/outcome_specs.yaml").read_text())["cases"])
    for cid, spec in (yaml.safe_load((ROOT / "evals/admission.yaml").read_text()).get("image_cases") or {}).items():
        out[cid] = {"checks": spec["checks"]}
    return out


def grade(step, cid, arm, sample, spec):
    path = CACHE / f"{step}__{cid}__{arm}__{sample}.json"
    if not path.exists():
        return None
    r = json.loads(path.read_text())
    failed = bool(r.get("error")) or r.get("status") != 200 or r.get("finish") == "length"
    base = dict(sample=sample, total_s=r.get("total_s"), first_answer_s=r.get("first_answer_token_s"),
                completion_tokens=r.get("completion_tokens"), reasoning_chars=r.get("reasoning_chars"),
                failed=failed, error=r.get("error"), finish=r.get("finish"), model_returned=r.get("model_returned"))
    checks = spec.get("checks") or []
    if failed:
        return base | dict(score=0.0, without_word_caps=0.0, graded_by="failed completion", notes=[r.get("error") or "length"])
    if checks:
        score, notes = run_checks(r["text"], checks)
        secondary = run_checks(r["text"], [c for c in checks if c["kind"] != "max_words"])[0]
        return base | dict(score=score, without_word_caps=secondary, graded_by="checks", notes=notes[:4])
    j = CACHE / f"judge__{step}__{cid}__{arm}__{sample}.json"
    if not j.exists():
        return None
    jr = json.loads(j.read_text())
    if jr.get("score") is None:
        return None
    return base | dict(score=float(jr["score"]), without_word_caps=float(jr["score"]), graded_by="judge",
                       notes=[str(jr.get("why"))[:200]])


def fmt(q):
    return f"{q['value']:.2f} [{q['ci95'][0]:.2f}, {q['ci95'][1]:.2f}]"


def main():
    sp = specs()
    result = {"intervals": "95% case bootstrap, 10000 draws, seed 11", "steps": {}}
    lines = ["# GPT-6.2 admission measurements", "",
             "Two fresh samples per case and arm, one request at a time. Scores are out of 10. "
             "Brackets are 95% case-bootstrap intervals (10,000 draws, seed 11). Latency is each case's "
             "median over its samples, then the median across cases. Differences are paired by case, "
             "candidate minus reference, with a centred paired bootstrap p. Failed or truncated replies "
             "score zero. No multiple-comparison correction.", ""]
    for step, cfg in PLAN["steps"].items():
        arms = list(cfg["arms"])
        rec = {a: {c: [g for n in range(PLAN["samples"]) if (g := grade(step, c, a, n, sp.get(c) or {})) is not None]
                   for c in cfg["cases"]} for a in arms}
        missing = [dict(case=c, arm=a, have=len(rec[a][c])) for a in arms for c in cfg["cases"]
                   if len(rec[a][c]) < PLAN["samples"]]
        complete = [c for c in cfg["cases"] if all(len(rec[a][c]) == PLAN["samples"] for a in arms)]
        subsets = {"all": complete}
        if step in ("hard", "hardest"):
            subsets["checked"] = [c for c in complete if (sp.get(c) or {}).get("checks")]
            subsets["judged"] = [c for c in complete if not (sp.get(c) or {}).get("checks")]
        out = {"complete_cases": len(complete), "planned_cases": len(cfg["cases"]), "missing": missing,
               "arms": {}, "paired": {}}
        lines += [f"## {step}: {len(complete)} of {len(cfg['cases'])} cases complete", "",
                  f"Lanes: {cfg['lanes']}.", ""]
        if missing:
            lines += [f"Unfinished cells: {len(missing)}. This step qualifies nothing.", ""]
        if not complete:
            result["steps"][step] = out
            continue
        per_case = {}
        for subset, ids in subsets.items():
            if not ids:
                continue
            lines += [f"### {step}, {subset} cases ({len(ids)})" if len(subsets) > 1 else "",
                      "", "| Arm | Score | Without word caps | Total s | First answer s | Output tokens (median) | Failed |",
                      "|---|---|---|---|---|---|---|"]
            for a in arms:
                vals = {c: {"score": S.mean(r["score"] for r in rec[a][c]),
                            "without_word_caps": S.mean(r["without_word_caps"] for r in rec[a][c]),
                            "total_s": S.median(r["total_s"] for r in rec[a][c]),
                            "first_answer_s": S.median((r["first_answer_s"] if r["first_answer_s"] is not None else r["total_s"]) for r in rec[a][c]),
                            "tokens": S.median((r["completion_tokens"] or 0) for r in rec[a][c])} for c in ids}
                per_case.setdefault(subset, {})[a] = vals
                summ = {}
                for m in ("score", "without_word_caps", "total_s", "first_answer_s", "tokens"):
                    v = [vals[c][m] for c in ids]
                    fn = S.mean if m in ("score", "without_word_caps") else S.median
                    summ[m] = {"value": round(fn(v), 4), "ci95": bootstrap(v, fn)}
                fails = sum(r["failed"] for c in ids for r in rec[a][c])
                summ["failed"] = fails
                out["arms"].setdefault(a, {})[subset] = summ
                lines.append(f"| {a} | {fmt(summ['score'])} | {fmt(summ['without_word_caps'])} | {fmt(summ['total_s'])} | "
                             f"{fmt(summ['first_answer_s'])} | {summ['tokens']['value']:.0f} | {fails} |")
            lines += ["", "| Comparison | Score difference | Without word caps | p | Paired time ratio |", "|---|---|---|---|---|"]
            for cand, ref in PAIRS[step]:
                c, r = per_case[subset][cand], per_case[subset][ref]
                pair = {m: compare([c[i][m] for i in ids], [r[i][m] for i in ids]) for m in ("score", "without_word_caps")}
                ratios = [c[i]["total_s"] / r[i]["total_s"] for i in ids]
                pair["time_ratio"] = {"value": round(S.median(ratios), 4), "ci95": bootstrap(ratios, S.median)}
                out["paired"].setdefault(subset, {})[f"{cand} vs {ref}"] = pair
                q, q2, t = pair["score"], pair["without_word_caps"], pair["time_ratio"]
                lines.append(f"| {cand} vs {ref} | {q['difference']:+.2f} [{q['ci95'][0]:+.2f}, {q['ci95'][1]:+.2f}] | "
                             f"{q2['difference']:+.2f} [{q2['ci95'][0]:+.2f}, {q2['ci95'][1]:+.2f}] | "
                             f"{q['paired_centred_bootstrap_p']:.3f} | {fmt(t)} |")
            lines.append("")
        out["per_case"] = {a: {c: [{k: v for k, v in r.items()} for r in rs] for c, rs in cases.items()} for a, cases in rec.items()}
        result["steps"][step] = out
    (HERE / "analysis.json").write_text(json.dumps(result, indent=1) + "\n")
    (HERE / "measurements.md").write_text("\n".join(lines).replace("\n\n\n", "\n\n") + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
