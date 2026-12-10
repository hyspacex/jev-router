# Growing the model pool

Written 2026-09-19. It covers five candidate models, the tiers the router
should have, and what each model had to show before it went live. The admission
test has run and `router.yaml` reflects the verdicts below. The sections after
"Verdicts" are the plan as it stood before the test, kept for the reasoning.

This file is also where the `quality_lanes` block in `router.yaml` points. Each
qualified model and effort pair there carries a `qualification_ref` naming a
heading below, and config load refuses a pair that names none. A verdict here
is what lets quota pressure move a request onto that pair; see
`docs/SEMANTIC_POLICY.md`, "Quality lanes". Note that "lane" means two things
in this repository: a named route in `router.yaml`, which is how the sections
below use it, and a `quality_lanes` entry, which is a set of measured pairs. A
route's failure fallbacks are not members of its quality lane.

## Verdicts (2026-09-19)

Full numbers are in `evals/ADMISSION.md`. Two samples per case, 5 to 12 cases
per step, so these show clear differences and nothing finer.

| Model | Verdict | Evidence |
| --- | --- | --- |
| glm-5.3 `(none)` | Takes the mid lane | 9.70 against the frontier model's 9.31 on 12 moderate code and analysis cases, at a third of the latency |
| gemma4-31b | Takes easy requests that carry an image. Not the general fast lane | Read all four test images. Scored 0.62 below the current fast model on plain easy work, mostly by over-answering |
| gpt-5.6-luna `(low)` | Fallback for the fast, image and mid lanes | Good answers (9.72) but slower than the frontier model on the same provider, so it buys nothing as a primary |
| gpt-6-luna `(low)`, gpt-6-sol `(low)` and `(xhigh)` | Equivalents in both directions (2026-09-24). gpt-5.6-luna left the pool | See "GPT-6 Sol and Luna (2026-09-24)" below |
| gpt-6.2-astra `(medium)`, `(xhigh)`; gpt-6.2-sol `(low)`, `(xhigh)` | Astra 6.2 is primary for the default and hardest routes; both join lanes as equivalents (2026-11-19) | See "GPT-6.2 Astra and Sol (2026-11-19)" below |
| grok-4.6 `(low)` | Fallback for the frontier lanes, never promoted by quota | 0.72 below the frontier model on nine hard cases |
| kimi-k3 `(none)` | Not admitted | Lost 11 of 12 blind pairwise comparisons on creative prose and ignored hard constraints in the prompt. Tested with thinking off only |

What the routing eval added after the models went in:

- Sending all moderate work to the mid lane under-routed nine
  faithfulness-sensitive cases (under-routing 1.2% to 5.8%). The
  `moderate_careful` rule keeps moderate work with `harm_if_wrong` at 0.45 or
  above on the frontier model. Code edits are exempt. With the rule, the 171
  cases score tier 92.4%, under-routed 1.2%, over-routed 6.4%, at a slightly
  lower cost than before.
- Before the 2026-09-20 reasoning qualification below, `tool_loop` sent
  requests with tool schemas to the
  frontier model when difficulty reaches its threshold (1.4 at zero pressure).
  Tools alone do not force frontier routing: the
  [strict-session pilot](evals/reports/2026-09-19-session-pilot/summary.md)
  supplied tool schemas and completed some tasks on Flash. That pilot did not
  test the mid model. The later GLM tool pilot below adds bounded tool-loop
  evidence but does not authorize broad promotion. The agentic slice
  contains 46 of the 171 classification cases.
- Only `acceptable_tiers` on the admission cases is a measured `mid` label. For
  other cases `evals/common.py` accepts mid where both neighbours are
  acceptable, or where the case is frontier-labelled at difficulty 2 or lower
  with no faithfulness need and no tool loop.

## GLM tool-driven coding pilot (2026-09-20 UTC)

**Pilot pass; broad qualification inconclusive. Routing unchanged.** The live
[GLM tool pilot](evals/reports/2026-09-20-glm-tool-pilot/summary.md) compared
`ollama/glm-5.3(none)` with `gpt-6-astra(medium)` on the eight existing isolated
coding tasks, once per model. Both completed 8/8 (95% Wilson interval
67.6%–100%); paired completion bootstrap p = 1.000 does not establish
equivalence. There were no capped or errored sessions. The run used 93 model
calls of the approved 192-call ceiling.

Median session wall time was 4.72 s for GLM (95% task-bootstrap interval
3.93–13.09 s) and 27.89 s for Astra (21.98–38.02 s). These are live session
measurements including tool overhead, not quota savings or repeated-run
latency estimates. GLM was slower on the CSV task. Both used the entire
12-call allowance on the multi-turn task.

This provides evidence of successful tool use on these bounded fixtures,
not general coding-agent reliability or long-context qualification. No
`quality_lanes` entry, routing rule, allowed-model list, live config or existing
binding was changed. Broader repeated tasks and predeclared acceptance
criteria are needed before promoting mid for general tool-driven traffic.

## GLM reasoning tool qualification (2026-09-20)

The owner requested enabling GLM for moderate tool traffic. The follow-up
[effort pilot](evals/reports/2026-09-20-glm-effort/summary.md) tested the actual
proxy at explicit low and high effort. GLM high completed 8/8 tasks (95%
Wilson interval 67.6%–100%); low completed 7/8 (52.9%–97.8%), with one call
cap. This is bounded operational admission, not broad frontier equivalence.
Astra low had four provider errors; no healthy-provider comparison is claimed.

Deployed after correcting the control's tuple-equality chance calculation to
prediction-versus-label-set membership. All four controls reran from cache;
the shuffled result is inside its permutation-null interval. A fresh live
admission selected GLM high via `moderate_tools`; no execution was sent.

The policy admits GLM high in a separate `moderate-tools` quality lane. Replace
`tool_loop` with `moderate_tools`, after `moderate_careful`, making Astra low
reachable for moderate careful work even when tools are present. Hard,
high-harm, image and low-confidence safeguards stay unchanged. GLM remains
outside `frontier-work`; existing strict bindings do not change. Non-tool
mid keeps its previously measured proxy `(none)` setting. Native Z.ai docs
require thinking, so the proxy's `(none)` must not be described as verified
native thinking-off behavior. See the report for sources and limitations.

## Per-rule lanes (2026-09-23)

`frontier-work` listed astra at low, medium, high and xhigh for five rules.
A lane lets any rule that names it be handed any of its pairs, so the file
claimed astra low was adequate for `very_hard` work. Nobody measured that. It
is now five lanes, one per rule, each holding only the pair that rule already
routes to:

| rule | lane | pair |
|---|---|---|
| `very_hard` | `hardest-work` | astra xhigh |
| `hard` | `hard-work` | astra high |
| `high_harm` | `high-consequence` | astra medium |
| `images_need_vision` | `vision-work` | astra medium |
| `moderate_careful` | `careful-moderate` | astra low |

No pair was added and no route changed, so admission picks the same model and
effort as before. One thing does change: an alias `max_effort` or a client
`min_effort` that pushes a frontier rule off its pair is now a routing error,
where before it quietly took another astra effort and was labelled qualified.
Neither the shipped nor the deployed configuration sets either.

A pair joins one of these lanes by passing on the whole population its rule
routes, never a slice of it. That is how quota can matter for strict `auto`
again: pressure only chooses between qualified pairs inside a lane, and
today every frontier lane has one. The unused `shift_with` on `hard` went
too; strict admission ignores it.

## grok effort for auto-conserve (2026-09-23)

`auto-conserve` sends grok-4.6 the work `auto` gives astra below the hardest
band. grok had only ever been configured and tested at `(low)`, picked for a
2.5 s first token. The `conserve` step in `evals/ADMISSION.md` asked whether a
higher effort earns its time: 17 frontier-labelled cases below the xhigh band,
all graded by their programmatic checks, 2 samples per route. Nothing was sent
to OpenAI, since that allowance was nearly spent; the astra reference is the
astra `(low)` scores earlier steps stored for 15 of the cases.

| grok-4.6 | mean, 17 cases | 95% CI | median latency | median out tokens |
|---|---|---|---|---|
| `(low)` | 9.15 | [8.52, 9.79] | 16.5 s | 799 |
| `(medium)` | 9.28 | [8.78, 9.79] | 46.1 s | 2555 |
| `(high)` | 9.34 | [8.89, 9.80] | 74.9 s | 4166 |

Paired against `(low)`, over all 17 cases neither higher effort is separable:
high +0.19 [-0.10, +0.53], p = 0.24. The gain sits on the six difficulty-3
cases, which is the population the `hard` rule routes: high +0.75
[+0.17, +1.39], paired bootstrap p = 0.034, better on 3 and worse on none.
Medium there is +0.54 [-0.20, +1.32], p = 0.14. On the 11 difficulty-2 cases
high is -0.12 [-0.30, 0.00] and takes three to five times as long. Six cases is
a small population, so treat the hard-band result as the best evidence there
is, not a settled one.

Verdict: in the `conserve` ruleset `hard` goes to grok `(high)` on the new
`frontier_grok_high` route, and every other rule that moved off astra stays on
grok `(low)`. Against the stored astra `(low)` scores, grok `(high)` sits
+0.17 [-0.40, +0.64] on the 15 shared cases and 8.95 against 9.03 on the six
hard ones. None of this qualifies grok for a lane, and those rules still record
`evidence: weak`: the `auto` rules use astra at medium and high, not low.

glm-5.3 `(high)` was a fourth route. It returned empty replies on two of the
first nine cases, which stops a run, and was dropped.

## GPT-6 Sol and Luna (2026-09-24)

GPT-6 Sol and Luna came out, and the owner asked for two things: use astra
more, at medium, and replace `auto-conserve`, which only ever saved astra, with
balancing that works whichever subscription is busy. Four admission steps in
`evals/ADMISSION.md` asked which pairs on different subscriptions, or at
different prices on the same one, are equally good for the same rule. 232 live
calls (about 170 OpenAI, 50 Ollama, 22 xAI), two samples per case, every score
from programmatic checks except five judge-graded hard cases. Fourteen checks
were found marking correct answers wrong while reading the replies (LaTeX
notation, "not just a formality" read as "just a formality"); they were fixed
and every route was regraded from the cache, as listed at the end of
`evals/ADMISSION.md`.

Intervals are 95% paired bootstrap intervals on the difference.

| step | cases | reference | candidate | difference | latency |
|---|---|---|---|---|---|
| `mid6` | 12 moderate | glm-5.3 `(none)` 9.79 | gpt-6-sol `(low)` | -0.24 [-0.61, +0.09] | 9 s vs 5 s |
| | | | gpt-6-luna `(low)` | -0.35 [-0.67, -0.10] | 6 s |
| | | | astra `(medium)` | -0.51 [-1.09, -0.06] | 16 s |
| | | | astra `(low)` | -0.26 [-0.53, -0.04] | 16 s |
| `faithful6` | 5 faithfulness | astra `(medium)` 9.60 | glm-5.3 `(none)` | -0.10 [-0.30, 0.00] | 2 s vs 23 s |
| | | | gpt-6-sol `(low)` | -0.40 [-0.75, -0.07] | 8 s |
| | | | gpt-6-luna `(low)` | -0.47 [-1.18, 0.00] | 7 s |
| `fast6` | 10 easy text | glm-5.3-flash 9.86 | gpt-6-luna `(low)` | -0.12 [-0.80, +0.43] | 3 s vs 2 s |
| | 4 easy images | gemma4-31b 9.00 | gpt-6-luna `(low)` | -1.67 [-6.00, +1.00] | misread the digits twice |
| `hard6` | 11 hard | astra `(high)` 9.45 | gpt-6-sol `(xhigh)` | -0.03 [-0.27, +0.17] | 31 s vs 35 s |
| | | | gpt-6-sol `(high)` | -0.30 [-0.49, -0.06] | 23 s |
| | | | grok-4.6 `(high)` | -0.40 [-1.15, +0.18] | 55 s |
| | | | astra `(low)` | +0.10 [-0.07, +0.27] | 28 s |

Prices, from OpenAI's API pricing page on 2026-09-24, per million input and
output tokens: astra $10 and $50, sol $2 and $10, luna $0.10 and $0.50. The
owner confirmed Codex meters its subscription the same way, so sol costs a
fifth of astra's allowance and luna a hundredth. That is the models'
`quota_cost` in `router.yaml`, and it is what lets sol take over from astra when
OpenAI is busy although they share a subscription.

Verdicts:

- **glm-5.3 keeps moderate work.** It was the best route there. Astra medium
  scored below it and is no better than astra low on this work, so moving
  moderate work to astra medium is not supported.
- **Careful moderate work moves from astra low to astra medium**, the best
  route on the faithfulness cases. glm-5.3 joins that lane as the equivalent
  for when OpenAI is busy. It sat 0.10 below. The routing eval's earlier finding
  that all such work on the mid model under-routes nine cases still stands, so
  glm-5.3 takes it only under pressure.
- **gpt-6-sol `(low)` is the equivalent for glm-5.3** on moderate work when
  Ollama is busy, with and without tools. Tool use rests on the owner's
  decision that GPT-6 is fit for tool-driven coding; no tool task was run.
- **gpt-6-luna `(low)` is the equivalent for glm-5.3-flash** on easy text work.
  It is not admitted for images; gemma4-31b keeps them.
- **gpt-6-sol `(xhigh)` is the equivalent for astra `(high)`** on hard work,
  and takes it when OpenAI is busy. Sol `(high)` is measurably worse and is
  not used.
- **grok-4.6 `(high)` stays out of every lane.** Its mean is within 0.5 of
  astra high, but its interval reaches 1.15 below and it is the slowest route.
- **gpt-5.6-luna leaves the pool.** GPT-6 Luna replaces it as the cheap
  OpenAI fallback. After regrading, it no longer passes the original `mid`
  step against astra: it shares astra's subscription and is not faster.
- **`auto-conserve` is retired.** `auto` now balances in both directions
  between measured pairs, so no decision it makes is `evidence: weak`. The
  alias stays, routing as `auto`, because one deployed session is bound under
  it.

Two limits. The hard cases sit near the ceiling: astra low scored as well as
astra high, so they show sol xhigh is not worse than astra high without
showing what extra effort buys at the top. Five of the hard cases are graded by
a gpt-5.6-sol judge. Its own family did not come out ahead there: sol high lost
all five to astra high.

Ollama's usage numbers come from its settings page, not its API, so the
`ollama` quota source reads them through codexbar with the browser's
ollama.com session. Without a signed-in browser on the router's machine it
reads as unknown, which is pressure 0.

## DeepSeek 1017 and Sol 6.1 (2026-10-27)

The DeepSeek part of this entry is re-examined in the
[rerun below](#deepseek-1017-rerun-2026-10-27); the verdict holds, for speed rather than quality.

Evidence: [refresh method](evals/reports/2026-10-27-model-refresh/METHOD.md),
[paired measurements](evals/reports/2026-10-27-model-refresh/measurements.md),
and [isolated coding pilot](evals/reports/2026-10-27-model-refresh/sessions/sessions.md).
Exact DeepSeek revision: `ollama/deepseek-v4.1-flash:1017`, not the rolling alias.

Completed moderate-text admission qualifies **gpt-6.1-sol low** as another
Ollama-pressure equivalent, ahead of the retained GPT-6 Sol low fallback.
It scored 9.55 [9.12, 9.92] against GLM none 9.71 [9.48, 9.93], paired difference
-0.16 [-0.43, +0.12], centred paired bootstrap p = 0.254. The different-provider
condition passes; it is not a speed upgrade. Fresh median latency was
15.24 s [11.74, 27.83] versus GLM 4.35 s [2.48, 5.01]. Score and latency intervals
are case-bootstrap 95% intervals; two samples per case, twelve cases. This is
bounded admission, not proof of general equivalence.

**Do not replace either GLM route with DeepSeek from this evidence.** On ten easy
text cases DeepSeek low scored 9.47 [8.67, 10.00] against Flash 10.00
[10.00, 10.00]; paired difference -0.53 [-1.27, 0.00]. It over-answered two simple
requests and is on the same subscription, not another capacity source. Fresh
median latency was 1.97 s [0.87, 2.47] versus Flash 0.79 s [0.48, 1.27]. DeepSeek
low also failed the same-provider speed condition on moderate text. DeepSeek max
consumed all 8,000 output tokens with an empty, truncated answer on the static
markup case; its stopped run remains in `stopped-empty/` and it was excluded from
further text calls, not silently dropped from the results.

The one-repeat, eight-task tool pilot completed 4/8 for DeepSeek max (50.0%,
95% Wilson [21.5%, 78.5%]), 7/8 for GLM high and 7/8 for Sol 6.1 low (both 87.5%,
[52.9%, 97.8%]). All three hit the multi-turn call cap; DeepSeek also capped both
implementation tasks and the environment task. The predeclared all-task criterion
was not met, so **no new tool pair is admitted**. Post-run inspection also found
hidden-test names leaking through pytest cache metadata left by preflight checks;
these are descriptive counts of a contaminated pilot, not clean model-comparison
evidence. Repair that isolation before using a follow-up to qualify tools.
Existing GLM high and Sol 6 low bindings and qualifications are retained, not
reinterpreted as fresh passes.

The hard-text stage was stopped after repeated Sol 6.1 xhigh timeouts on the
buy-versus-rent case. It did not complete the planned population, so no new hard
pair is admitted. The five-case faithful-text screening does not establish full
coverage of the tool-bearing careful/high-consequence populations; existing
careful-work routes are unchanged. Full decision: [refresh summary](evals/reports/2026-10-27-model-refresh/SUMMARY.md).

The local configuration adds Sol 6.1 low to `moderate-work` only. Image, high-harm,
hardest-work and tool lanes remain unchanged. A conservative 400k operational
window is retained, not the advertised 1.05M limit; no long-context qualification
was performed. `quota_cost: 0.2` comes from the standard $2/$10 per-million-token
input/output price versus Astra $10/$50, not fitting the evaluation results:
[official model reference](https://developers.openai.com/api/docs/models/gpt-6.1-sol).
No real model is marked adaptive-effort verified. No existing model profile or
allowed-model entry is removed, so existing strict bindings retain their model.

## DeepSeek 1017 rerun (2026-10-27)

Evidence: [rerun summary](evals/reports/2026-10-27-deepseek-rerun/SUMMARY.md),
[plan written before the run](evals/reports/2026-10-27-deepseek-rerun/plan.json),
[measurements](evals/reports/2026-10-27-deepseek-rerun/measurements.md).

The refresh above compared DeepSeek with reasoning on against GLM with it off,
mis-graded a correct `re.VERBOSE` regex, and timed DeepSeek while the tool
pilot ran on the same subscription. The rerun fixed the grader, measured what
each effort suffix does, ran one request at a time with arms interleaved, and
used 26 check-graded cases with 3 fresh samples each.

**The verdict stands: GLM Flash none and GLM none stay the easy and moderate
primaries.** DeepSeek scored -0.43 [-1.03, +0.12] on easy and -0.12
[-0.53, +0.14] on moderate, within the 0.5 gap, but took 1.66x [1.30, 1.80] and
2.55x [1.60, 3.70] as long. Its first answer token on moderate text came after
5.6 s, against 0.54 s. It reasons at every suffix and under every reasoning
field this proxy passes, so it cannot be sent without reasoning.

Against GLM `(medium)`, the only GLM setting that reasons through this proxy,
DeepSeek is 2 to 3 times faster and scores level on easy text and +0.76
[-0.02, +2.12] on moderate. GLM medium exhausted 16,000 tokens three times.
This agrees with the public max-effort benchmarks, but it does not decide
the production routes, which do not ask GLM to reason.

`ollama/glm-5.3(high)`, the tool route, barely reasons through this proxy.
`(low)` and `(high)` behave alike; only `(medium)` thinks. A DeepSeek tool
qualification is still open; it waits on hidden-check isolation in
`evals/run_sessions.py`.

## Gemini 4 Argon for writing (2026-10-31)

Superseded on 2026-12-09: Carbon replaced Argon by owner decision. See "Claude and
Gemini native lanes (2026-12-09)". The test below is kept as Argon's record.

The owner asked to route writing to Gemini 4 Argon at medium effort on the
Antigravity subscription. It took the specialist bar in `evals/ADMISSION.md`,
in two bands fixed before the run, each against the route those cases take
today: blind pairwise judging, net rate at least +0.50, and the score floor.
Two samples per case, 100 live calls, no empty or truncated replies.

| step | cases | incumbent | Argon medium | incumbent score | pairwise | median latency |
|---|---|---|---|---|---|---|
| `writing_mid` | 3 moderate creative | glm-5.3 `(none)` | 8.83 | 8.00 | 5 wins, 0 losses, 1 undecided, net +1.00 | 47 s vs 3 s |
| `writing_easy` | 6 easy creative and polish | glm-5.3-flash `(none)` | 8.61 | 7.92 | 6 wins, 2 losses, 2 undecided, net +0.50 | 17 s vs 0.7 s |

The score intervals overlap in both steps ([8.57, 9.10] against [7.08, 8.92];
[8.06, 9.17] against [6.36, 9.47]), and nine cases show a clear difference at
best. Both steps pass, so the `writing` rule has no difficulty floor.

Limits:

- `writing_easy` passes exactly at the floor, and only on its creative cases:
  8.17 against 6.00 on three of them, then 9.06 against 9.83 on three polish
  cases, with 1 pairwise win and 2 losses there. The polish cases are too few
  to conclude from, but they do not show Argon doing better than Flash on
  everyday polish, and it answers about 25 times slower.
- No `high-stakes-writing` case was run. The rule can reach that label only
  when no harm rule takes the request, so that part of its population is
  unmeasured.
- The judge is gpt-5.6-sol `(high)`, and the rubric rather than any check
  graded every creative score.
- Tools, images and long context were not tested. The rule requires no tools,
  and the 400k window is operational, not Google's advertised 1,048,576
  ([model docs](https://ai.google.dev/gemini-api/docs/models/gemini-4-argon)).
  `quota_cost` stays at its default of 1, because a subscription's meter was not
  measured.
- The model is listed only as `gemini-4-argon-high`. Probed once on one prompt
  through the proxy: `(none)` and `(low)` spent no reasoning tokens, `(medium)`
  spent 2,809 and 5,551, the bare name 3,793 and 5,696, and `(high)` and `(max)`
  ran past 200 s. An invented suffix also behaved like the bare name, so the
  proxy does not validate suffixes and `(medium)` may simply be the default.

Replayed from the Jev disk cache (`policy_replay`, no live calls), the rule moves
16 of the 171 routing cases to Argon and no others. Under-routing stays at 1.8%
[0.6, 5.0]. Tier accuracy falls from 92.4% [87.4, 95.5] to 86.0% [80.0, 90.4] and
over-routing rises from 5.8% [3.2, 10.4] to 12.3% [8.2, 18.0]: the eval counts
Argon as frontier, and 11 of the 16 are labelled `fast` only. Those labels were
left alone. The move is deliberate, and it is a real cost in latency.

Failure fallbacks are glm-5.3 `(none)` and astra `(medium)`. Neither joins the
`writing` lane. A strict binding has no fallback, so an Antigravity outage fails
its bound sessions as usual.

## GPT-6.2 Astra and Sol (2026-11-19)

Evidence: [summary](evals/reports/2026-11-19-gpt-6-2/SUMMARY.md),
[plan written before the run](evals/reports/2026-11-19-gpt-6-2/plan.json),
[measurements](evals/reports/2026-11-19-gpt-6-2/measurements.md).

OpenAI released GPT-6.2 Astra at $8/$40 per million input and output tokens,
against GPT-6 Astra's $10/$50, and GPT-6.2 Sol at $2/$10, Sol 6.1's price
([Astra 6.2](https://developers.openai.com/api/docs/models/gpt-6.2-astra),
[Sol 6.2](https://developers.openai.com/api/docs/models/gpt-6.2-sol)). So
`quota_cost` is 0.8 and 0.2. Five steps compared them with fresh samples of
the pairs each lane uses today: 13 moderate, 5 faithfulness, 4 image and 11
hard cases (6 checked, 5 judged by Kimi K3). Two samples per case, one request
at a time, 347 HTTP attempts, no failed completions.

| step | candidate | reference | difference | time ratio |
|---|---|---|---|---|
| moderate | gpt-6.2-sol `(low)` | glm-5.3 `(none)` 9.57 | +0.23 [-0.11, +0.57] | 1.96 |
| moderate | gpt-6.2-sol `(low)` | gpt-6.1-sol `(low)` 9.55 | +0.25 [-0.14, +0.68] | 0.59 |
| moderate | gpt-6.2-astra `(medium)` | gpt-6-astra `(medium)` 9.20 | +0.39 [-0.34, +1.21] | 0.58 |
| faithful | gpt-6.2-astra `(medium)` | gpt-6-astra `(medium)` 9.60 | -0.10 [-0.64, +0.33] | 0.84 |
| vision | gpt-6.2-astra `(medium)` | gpt-6-astra `(medium)` 10.00 | 0.00 | 1.47 |
| hard | gpt-6.2-astra `(high)` | gpt-6-astra `(high)` 9.12 | -0.19 [-0.75, +0.20] | 0.55 |
| hard | gpt-6.2-sol `(xhigh)` | gpt-6-astra `(high)` 9.12 | -0.22 [-0.57, +0.15] | 0.96 |
| hardest | gpt-6.2-astra `(xhigh)` | gpt-6-astra `(xhigh)` 9.35 | -0.17 [-0.45, +0.09] | 0.39 |

The plan set a replacement rule for a same-family primary: lower bound above
-0.5, point estimate no worse than -0.25, no more than 1.25x the time, no
dearer. Astra 6.2 met it at medium on moderate text and at xhigh on hard work.
It missed it at high (lower bound -0.75), on the five faithfulness cases (lower
bound -0.64) and on the image cases (2.8 s against 2.0 s, both perfect).

Verdicts:

- **gpt-6.2-astra is the primary of `frontier_medium` and `frontier_xhigh`**,
  so of the default rule, the low-confidence gate, the strict aliases'
  `admission_fallback`, `settings.default_route` and `very_hard`. Those routes
  carry tool traffic too, and these were text cases. Extending the verdict to
  that traffic is the owner's decision, as the GPT-6 one was. gpt-6-astra is
  each route's first fallback.
- **gpt-6-astra keeps `hard`, `moderate_careful`, `high_harm` and
  `images_need_vision`.** The last two now use `protected_medium`, a route
  that is `frontier_medium` as it was. `high-consequence` and `vision-work`
  are unchanged.
- **gpt-6.2-sol `(low)` is the first equivalent for glm-5.3 on moderate
  text**, ahead of gpt-6.1-sol, which it beat on time.
- **gpt-6.2-astra `(high)` and gpt-6.2-sol `(xhigh)` join `hard-work`, and
  gpt-6.2-astra `(medium)` joins `careful-moderate`**, as equivalents on the
  same subscription at a lower `quota_cost`. Above 0.75 OpenAI pressure,
  gpt-6-sol `(xhigh)` is still the stand-in for hard work. The two Sols are
  the same price and were never compared directly.
- Only the measured efforts are exposed: medium, high and xhigh for Astra 6.2,
  low and xhigh for Sol 6.2. Sol 6.2 is not an image model here. Both keep
  the conservative 400k window. No tool pair is added, and no model leaves
  the pool.

Every Astra 6.2 point estimate on faithful and hard work is a little below
Astra 6. On the six checked hardest cases alone the gap is -0.27
[-0.60, 0.00], and every point of it, read reply by reply, was a correct
answer that a pattern missed (word order, LaTeX, a period in `w.mu`). The
plan forbade regrading, so the scores stand. Under OpenAI pressure, hard work
now goes to gpt-6.2-astra high from the 0.6 threshold to 0.75, then to
gpt-6-sol xhigh. Astra
6.2 writes about half the output tokens, which is most of its speed. Replayed
from the Jev cache, the change moves 11 of the 171 routing cases from
gpt-6-astra to gpt-6.2-astra at the same effort, and tier accuracy does not
move.

## Claude and Gemini native lanes (2026-12-09)

Evidence: [summary](evals/reports/2026-12-09-claude-native/SUMMARY.md),
[plan written before the run](evals/reports/2026-12-09-claude-native/plan.json),
[measurements](evals/reports/2026-12-09-claude-native/measurements.md), and
the research notes with sources in `evals/reports/2026-12-09-claude-native/research/`.

The owner asked where Claude Opus 5.5 and Fable 5.2 belong at each effort,
and then where the Gemini 4 models belong. The Claude models were measured as
whole Claude Code sessions; the Gemini models were placed from public evidence
only, by the owner's choice, because the Google plan is short on quota.

**Measured.** 26 sessions on six hard coding tasks with hidden checks, eight
arms (both models at low, medium, high and xhigh). The quota guard stopped the
run a quarter of the way through its plan. Every session passed, including
Opus low on four of six tasks, so the tasks do not separate the pairs on
quality. They do price them, at list price per session:

| effort | Opus 5.5 | Fable 5.2 |
|---|---|---|
| low | $0.13, 29 s | $0.45, 60 s |
| medium | $0.41, 104 s | $0.47, 72 s |
| high | $0.52, 123 s | $1.26, 215 s |
| xhigh | $1.09, 321 s | $3.71, 659 s |

Arms did not all get the same tasks; the report has the per-task table.

Verdicts. Every one is provisional, as the Native Pilot's were: no session
ran on Codex or Antigravity, so nothing here compares harnesses.

- **Opus 5.5 keeps medium in `native_hard` and high in `native_frontier`.**
  No step up earned its cost on these tasks, and public data puts medium as
  its best value. `max` leaves the ladder: one index point for 1.7 times the
  cost on Artificial Analysis.
- **Fable 5.2 high is the only pair of a new top lane, `native_apex`,**
  reached by escalation, or as the last fallback when no weaker pair is on
  the host. It matches Opus max on Artificial Analysis's
  Coding Agent Index at 60% of the cost. No rule maps to it, because Fable
  has its own weekly cap on a Max plan and the router cannot see that window.
  Fable xhigh cost 3.5 times high here with no gain and gets no lane.
- **Hydrogen replaces Neon in the two volume lanes:** medium in
  `native_fast`, high in `native_workhorse`. Neon's low and medium are its
  weak settings (44 and 55 on the Intelligence Index against 60 at high).
  Hydrogen high scores level with Neon medium on AI Coding Daily (84.8
  against 84.1) at about half the Antigravity quota in one measured run. It
  stays out of `native_hard`: on Bito's long sessions it trails Opus 5.5,
  77.6% against 86.9%.
- **Neon high leads a new specialist lane, `native_design`,** for requests
  labelled `design-or-review`, with Opus medium as the equivalent. Neon has
  the highest bug-finding score on AI Coding Daily (9.92 of 10 against Opus
  high 8.37). For visual design it is the best-value model, not the best:
  Fable and Opus rank above it on WebDev Arena and DesignArena. The
  placement there is the owner's preference.
- **Opus medium leads a new specialist lane, `native_writing`,** for
  `creative-prose` and `high-stakes-writing`, with Carbon medium as the
  equivalent. Opus first is the owner's decision: the Claude plan has the
  most headroom. Model-judged boards also rate Opus's prose cleaner (EQ-Bench
  creative 2,055 against Carbon 1,799), while blind human votes tie (Arena
  Creative Writing 1,518 each). `everyday-polish` stays on the difficulty
  ladder.
- **Carbon replaces Argon everywhere, by owner decision.** Google deprecates
  Argon on 2026-12-15 and sends its calls to Carbon, and T3 Code's
  Antigravity catalog no longer lists Argon as a model. The proxy `writing`
  route and its quality lane now name `gemini-4-carbon` at medium. Carbon was
  not tested: the 2026-10-31 verdict below was Argon's. On 2026-12-09 the
  deployed proxy listed no Gemini model at all, so that route had been
  running on its fallbacks, and `upstream_id: gemini-4-carbon` is a guess
  until the proxy serves one. `gemini-4-argon` leaves the pool; a session
  bound to it needs a fresh resolve.

Specialist lanes are off the difficulty ladder. `task_lanes` sends work to
them only when the matched rule would have used `native_fast` or
`native_workhorse`; hard, harm and careful rules keep their lanes.
Escalation and fallthrough skip them, and they may reuse a pair a ladder lane
holds.

Not done: Antigravity's Orchestrator modes are not targets (they expose no
effort option), and Opus low is not in the lower lanes. It passed four of four
hard tasks, but the plan asked for the routine band first and that band did
not run.

Limits: six tasks, one repeat, unbalanced arms, tasks written by Opus 5.5,
list-price cost, public cross-vendor numbers that disagree in places.

## Evidence so far

Measured through the proxy on 2026-09-19. One streamed 400-token coding prompt
and one tool-call probe per model, so treat each number as a single sample.
Every model returned a correct tool call.

| Model | First token | Speed | Effort control that works | Vision | Context |
| --- | --- | --- | --- | --- | --- |
| glm-5.3-flash (in pool) | 0.6 s | ~157 tok/s | `(none)` | no | 128K |
| gpt-6-astra (in pool) | 1.6 s | ~32 tok/s | low to max | yes | 1.05M |
| gemma4-31b | 0.8 s | ~290 tok/s | has no reasoning by default | yes | 256K |
| glm-5.3 | 0.4 s | ~190 tok/s at `(none)` | `(none)` turns thinking off. Default effort is max, and it spent all 400 tokens thinking and returned nothing | not stated | 1M |
| kimi-k3 | 0.8 s | ~84 tok/s | `(none)` nearly off, `(low)` light | yes | 1M |
| grok-4.6 | 2.5 s at `(low)`, 11.5 s at default | ~41 tok/s | `(low)` | not stated | 500K |
| gpt-5.6-luna | 1.6 to 2.2 s | ~53 tok/s | none to max; low and none looked the same | yes | 1.05M |

Vendor claims, not independently checked here:

- GLM-5.3: Z.ai calls it their flagship and the strongest open-weights coding
  model, with large gains on long agentic tasks.
- Kimi K3: built for long coding sessions and agentic knowledge work; reads
  images and video. An earlier in-house writing comparison and EQ-Bench both put
  it at or near the top for creative prose.
- Gemma 4 31B: MMLU Pro 85.2, GPQA Diamond 84.3, LiveCodeBench v6 80.0, MMMU Pro
  76.9, MRCR v2 66.4 (Google's numbers).
- Grok 4.6: xAI calls it their most intelligent and fastest model, for code and
  chat.
- GPT-5.6 Luna: OpenAI's cheapest 5.6 model, "optimized for cost-sensitive
  workloads". Sol and Terra sit above it.

No independent benchmark data was gathered for these five. The admission test
below is how this project gets its own.

## How many tiers

Three tiers and one specialist lane. No more.

More candidates make a router worse unless the models differ in ways that
matter, and the classifier is right about the tier roughly nine times in ten
with two tiers. Each extra lane adds a boundary it can get wrong. So a lane has
to pay for itself with a measured difference.

| Lane | Takes | Today | Proposed | Why |
| --- | --- | --- | --- | --- |
| Fast | difficulty below 1.4, low harm | glm-5.3-flash `(none)` | keep, or gemma4-31b | Gemma is about twice as fast and reads images. Today every image request goes to Astra, even a trivial one |
| Mid (new) | difficulty 1.4 to 2.4, low harm | gpt-6-astra `(low/medium)` | glm-5.3 `(none)` | This band is most of the Astra traffic. Astra streams at ~32 tok/s. GLM-5.3 streams about six times faster and is claimed to be a strong coder. This is the largest practical gain on offer |
| Frontier | difficulty 2.4 and up, or harm 0.8 and up | gpt-6-astra | keep | Cheap models failed the faithful-summary case outright. Harm stays a frontier-only rule |
| Creative prose (specialist) | task is creative-prose | whatever the difficulty picks | kimi-k3 `(none)` or `(low)` | The one task where a non-frontier model is reported to beat the frontier one. The classifier already emits this label, so the lane needs no new question |

Effort. The outcome benchmark found no gain from extra effort on either pool
model, and xhigh doubled Astra's latency. So each lane gets one effort, and the
frontier lane gets two: `low` by default and `high` at difficulty 2.4 and up.
Keep `xhigh` only at the very top of the scale until a run on hard cases says
otherwise. That earlier run was small and mostly easy cases.

Not a lane:

- grok-4.6 is an overflow for the frontier lane on a different subscription. The
  classifier should never choose it. See fallbacks below.
- gpt-5.6-luna measured the same speed as its larger siblings. Its selling
  point is price, which a flat subscription does not pay. It belongs in the pool
  only if the admission test shows it matches glm-5.3 in the mid band, where it
  would be the mid-lane fallback on a second subscription.

## Fallbacks (built)

Built on 2026-09-19, along with providers, the circuit breaker and
quota-aware routing. README.md has the configuration reference and DESIGN.md
has a "Fallbacks and quota" section on the choices. What shipped:

- `providers:` in `router.yaml`. A provider is one account or subscription,
  and every model names one. Rate limits, outages and quota belong to it.
- Named `routes:`. Each has a primary and an ordered `fallbacks` list. A rule
  says `use: {route: name}`, and `use: {model, effort}` still works.
- The forwarder moves to the next entry on 429, any 5xx, a refused connection
  or a timeout before the first byte, and never after a byte has been sent.
  It sets `X-Router-Fallback: <n>` and logs why the earlier entries failed.
- One difference from the plan above: a conversation served by a fallback **is**
  pinned, to the model that actually answered. Leaving the pin on a failing
  primary would send every later turn into the same failure and would throw
  away the serving provider's prompt cache. The decision row keeps the
  intended primary and the reason separately.
- A circuit breaker per provider: three consecutive failures open it for 120 s,
  doubling to a cap, then one half-open trial. `GET /router/providers`.
- Both config guards from the plan: `efforts` already excluded levels that do
  not work, and `default_effort` is now a model field. A model that declares
  one is never sent bare, and the value is validated against its `efforts`.

The lane names shipped as `fast` and `frontier_low` through `frontier_xhigh`,
matching the rules that already existed. Every lane has an empty `fallbacks`
list today, because there is one model per provider. Adding the models below
is a config edit.

Proposed order once the admission test passes: frontier is astra, then
grok-4.6 `(low)`. Mid is glm-5.3, then luna `(low)`, then astra `(low)`. Fast
is the fast model, then the mid model. Creative is kimi-k3, then the frontier
route. Mark an entry `equivalent: true` only when the admission test says it
is as good as the primary for that lane; that flag is the only thing that lets
quota pressure promote it ahead of the primary.

## Admission test

A model earns a lane by running the outcome benchmark on that lane's cases. It
passes if its mean score is within 0.5 points of the incumbent and it is at
least 30% faster, or sits on a different subscription. A specialist lane has a
higher bar: it must beat the incumbent by 0.5 or more in blind pairwise judging.
Programmatic checks override the judge, because the judge disagreed with checks
on a third of cases.

The proxy slows down after roughly 300 calls in a session, so the test is sized
to fit one session. Two samples per case and route.

| Order | Question | Cases | Routes | Calls |
| --- | --- | --- | --- | --- |
| 1 | Can glm-5.3 or luna hold the mid band? | 12 cases at difficulty 1 to 2, mostly code | glm-5.3 `(none)`, luna `(low)`, astra `(low)` | 72 |
| 2 | Do the cheap models fail faithful work? | 5 faithful-summary and extraction cases | glm-5.3, gemma4, kimi-k3 | 30 |
| 3 | Is gemma4 a better fast model? | 10 easy cases, plus 4 with images | gemma4, glm-5.3-flash | 48 |
| 4 | Does kimi-k3 win creative prose? | 6 creative cases, judged pairwise | kimi-k3 `(none)`, astra `(low)` | 24 |
| 5 | Is grok-4.6 a safe frontier overflow? | 10 hard cases | grok-4.6 `(low)`; astra from cache | 20 |

That is about 195 model calls and up to 80 judge calls. Step 2 decides whether
the harm rule must also keep requests away from the mid lane.

## Work on the classifier side

The mid lane uses the difficulty score that already exists, so it needs no new
question. It does need new labels. `acceptable_tiers` in `cases.yaml` knows only
fast and frontier, so the outcome run in step 1 has to supply mid-tier labels
before `tune.py` can place the two cutoffs. Difficulty lands within tolerance
on about 75% of cases. With three tiers, more decisions sit near a cutoff.
Expect tier accuracy to drop a few points, and judge the change on
under-routing and on latency at the chosen route.

## Order of work

1. ~~Add `fallbacks` and `default_effort` to the config and the forwarder,
   with tests.~~ Built. Quota-aware routing came with it, so a second
   subscription can be added and load can be shifted between the two without
   more code.
2. Run admission steps 1 and 2. Add the mid lane if glm-5.3 passes.
3. Run steps 3 to 5 in a second session. Add what passes.
4. Relabel, rerun `run_eval.py`, run `tune.py`, and review a week of feedback
   before adding anything else.

One note for step 2 and after. Every lane's difficulty cutoff can now be made
sensitive to a provider's quota pressure. Tune the calm numbers first, with
every quota source disabled, and only then decide what `max_shift` each rule
should carry. The tuner searches the base thresholds and does not touch the
shifts.

## Native Pilot (2026-12)

The lanes below were revised on 2026-12-09; see "Claude and Gemini native
lanes (2026-12-09)" above. Pairs that still cite this heading are unchanged.

The December pilot provisionally admits the pairs below for native coding
threads. Each row is a harness, model, and effort combination. The pilot
policy may steer quota-sensitive requests between pairs in the same lane
when the host catalog confirms that the pair is available.

| Lane | Preferred pair | Alternative in the same lane |
| --- | --- | --- |
| `native_fast` | Antigravity · `gemini-4-neon` · `low` | Codex · `gpt-6.2-sol` · `low` |
| `native_workhorse` | Codex · `gpt-6.2-sol` · `medium` | Antigravity · `gemini-4-neon` · `medium` |
| `native_hard` | Codex · `gpt-6.2-sol` · `high` | Claude Code · `claude-opus-5-5` · `medium` |
| `native_frontier` | Claude Code · `claude-opus-5-5` · `high` | Codex · `gpt-6.2-sol` · `xhigh` |

These are provisional admissions for T3 Code and Omnigent. Outcome and
latency comparisons still need whole-harness trials. Per-turn effort changes
ship disabled pending the prompt-cache probe for each harness.
