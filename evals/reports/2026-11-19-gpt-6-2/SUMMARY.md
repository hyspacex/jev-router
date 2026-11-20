# GPT-6.2 Astra and Sol: admission decision

2026-11-19. **347 HTTP attempts against a ceiling of 400:** 276 benchmark
cells, 50 judge calls, 14 probes, and 7 retries after OpenAI answered
"servers overloaded" (502) or the proxy parked its credential (503). Every
planned cell finished. No reply was empty, truncated or timed out, and no arm
was stopped. The plan in `plan.json` was written before the first benchmark
call; its one amendment, the judge, is recorded in it.

## Config decision

- **gpt-6.2-astra becomes the primary of `frontier_medium` and
  `frontier_xhigh`.** It met the replacement rule on moderate text at medium
  and on the hard cases at xhigh, at about half the time and four fifths of
  the price. Those routes also carry tool traffic, which text cases cannot
  qualify. Extending the text verdict to them is the **owner's decision**
  (2026-11-19). `settings.default_route` and the strict aliases'
  `admission_fallback` follow `frontier_medium`.
- **gpt-6-astra stays the primary for hard, careful, high-harm and image
  work.** Astra 6.2 high missed the replacement rule on the hard cases (lower
  bound -0.75). Medium missed it on the five faithfulness cases (lower bound
  -0.64) and on image latency. Image and high-harm rules move to a new route,
  `protected_medium`, which keeps gpt-6-astra medium. Both rules are protected,
  so quota never moves them.
- **gpt-6.2-sol low becomes the first equivalent for glm-5.3 on moderate
  text,** ahead of Sol 6.1 low. It scored above both and ran in 0.59x Sol
  6.1's time.
- **New equivalents:** gpt-6.2-astra high and gpt-6.2-sol xhigh in `hard-work`,
  and gpt-6.2-astra medium in `careful-moderate`. Each passes the equivalent
  rule because it is on the same subscription at a lower `quota_cost`. Under
  OpenAI pressure, hard work now steps down in two stages. From the 0.6
  threshold to 0.75 it goes to Astra 6.2 high, whose pressure counts at 0.8.
  Above 0.75 it goes to gpt-6-sol xhigh, as before. No run has compared the
  two Sols directly, so the same-priced Sol 6.2 xhigh sits behind Sol 6.
- **No change to tool lanes, image lanes, `high-consequence` or the
  classifier.** No model leaves the pool, so existing strict bindings keep
  their model.

## Evidence

Scores are out of ten. Differences are candidate minus reference, paired by
case, with 95% case-bootstrap intervals (10,000 draws, seed 11). Time ratio
is the median of per-case ratios. Full tables, including first-answer
latency, output tokens and the checked/judged split, are in `measurements.md`.

| Step (cases) | Candidate vs reference | Score difference | Time ratio | Rule | Met? |
| --- | --- | --- | --- | --- | --- |
| moderate (13) | Sol 6.2 low vs GLM none | +0.23 [-0.11, +0.57] | 1.96 | equivalent, other provider | yes |
| moderate (13) | Sol 6.2 low vs Sol 6.1 low | +0.25 [-0.14, +0.68] | 0.59 | ordering | ahead |
| moderate (13) | Astra 6.2 medium vs Astra 6 medium | +0.39 [-0.34, +1.21] | 0.58 | replacement | yes |
| faithful (5) | Astra 6.2 medium vs Astra 6 medium | -0.10 [-0.64, +0.33] | 0.84 | replacement / equivalent | no / yes |
| vision (4 images) | Astra 6.2 medium vs Astra 6 medium | 0.00 [0.00, 0.00] | 1.47 | replacement | no (2.8 s vs 2.0 s) |
| hard (11) | Astra 6.2 high vs Astra 6 high | -0.19 [-0.75, +0.20] | 0.55 | replacement / equivalent | no / yes |
| hard (11) | Sol 6.2 xhigh vs Astra 6 high | -0.22 [-0.57, +0.15] | 0.96 | equivalent, lower cost | yes |
| hardest (11) | Astra 6.2 xhigh vs Astra 6 xhigh | -0.17 [-0.45, +0.09] | 0.39 | replacement | yes |

Arm scores and median seconds per case:

| Step | Arm | Score | Median s |
| --- | --- | --- | --- |
| moderate | GLM-5.3 none | 9.57 [9.13, 9.93] | 3.7 |
| moderate | Sol 6.1 low | 9.55 [9.13, 9.90] | 11.4 |
| moderate | Sol 6.2 low | 9.80 [9.51, 10.00] | 8.2 |
| moderate | Astra 6 medium | 9.20 [8.34, 9.87] | 12.4 |
| moderate | Astra 6.2 medium | 9.59 [9.17, 9.94] | 6.9 |
| faithful | Astra 6 medium | 9.60 [9.03, 10.00] | 16.5 |
| faithful | Astra 6.2 medium | 9.50 [8.50, 10.00] | 11.0 |
| hard | Astra 6 high | 9.12 [8.57, 9.59] | 23.8 |
| hard | Astra 6.2 high | 8.93 [8.23, 9.55] | 12.3 |
| hard | Sol 6.2 xhigh | 8.91 [8.13, 9.59] | 23.6 |
| hardest | Astra 6 xhigh | 9.35 [8.73, 9.82] | 52.7 |
| hardest | Astra 6.2 xhigh | 9.18 [8.56, 9.70] | 21.9 |

Astra 6.2 writes about half as many output tokens as Astra 6 at every
effort; at xhigh the median was 772 against 2,218. That is most of its speed.
Token counts here are not a measured quota saving.

## Limits

- Every point estimate for Astra 6.2 on the faithful, hard and hardest cases
  is slightly below Astra 6. On the six checked hardest cases alone the gap is
  -0.27 [-0.60, 0.00], which by itself would not clear the -0.5 bound.
  Reading the replies, every checked point Astra 6.2 lost there was a correct
  answer the pattern missed. The group-theory proof (both samples) said
  "intersect trivially" against a pattern that wants "trivially intersect".
  The deadlock answer said "while holding `w.mu`", and the period breaks the
  pattern's no-period window. The same proof patterns missed Astra 6.2 high's
  LaTeX `\(5\)` and `\bmod`. The plan forbids regrading during the
  run, so the scores above stand as graded. The hard cases sit near the
  ceiling. They show Astra 6.2 is not clearly worse, not that it is as good on
  the hardest work.
- No judged reply exceeded the 14,000 characters the judge reads. Astra 6's
  longest was 9,733.
- Text and four synthetic images only. No tool loop, no long context. The
  coding-session harness still leaks hidden-check metadata through the pytest
  cache, so no tool qualification was attempted.
- The five judged hard cases were scored by Kimi K3 at medium. The plan
  first named Claude Opus 5.5, but the proxy's Anthropic key had reached its
  usage limit. Kimi is from another family than every arm it judged. Its scores
  are not comparable with the 2026-09 `hard6` scores, which a GPT-5.6 Sol judge
  gave.
- Effort suffixes are what the proxy accepted. A trivial probe answered in
  about 2 s at every Astra effort, so the probe does not show the native
  reasoning budget. OpenAI's model pages list no effort levels for 6.2 and
  say the API refuses `none`; only the measured efforts are exposed.
- Latency went through a shared subscription in launch week, with uncontrolled
  outside load. Arms were interleaved one request at a time, so each arm met
  the same load.

## Classifier controls

The four controls ran from the Jev disk cache before and after the change
(`controls/`, `controls-after/`): `policy_replay`, 0 live calls each. Tier
accuracy is unchanged: tuning 86.7% [79.4, 91.6], held out 88.2%
[76.6, 94.5], Wilson intervals, identical per case. Eleven of 171 cases change
model at zero pressure, all from gpt-6-astra to gpt-6.2-astra at the same
effort: nine at medium (low-confidence gate) and two at xhigh. The
shuffled-label control stays within permutation chance: 60.2%, chance 56.5%
[50.3, 62.6], p = 0.144. Constant-state, constant-policy and length-only
score 46.2%, 63.2% and 36.8% after, the same as before; none matches the
real ladder.

## Artifacts

- `plan.json`: questions, arms, budget, failure and decision rules, written before the run.
- `run.py`: the live runner (`--mode plan|probe|run|judge`). `analyze.py`: offline analysis.
- `probes.json`, `wire-attempts.json`, `manifest.json`: probes, every HTTP attempt, the final state.
- `measurements.md`, `analysis.json`: every arm, pair and subset, with per-sample records.
- `controls/`, `controls-after/`: cache-only classifier controls.

Replies are in the git-ignored `evals/.cache/gpt62-2026-11-19/`. Rerunning
`run.py` spends quota. `analyze.py` reads only the cache.
