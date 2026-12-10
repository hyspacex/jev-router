# Claude and Gemini models in the native lanes: evidence and decision

2026-12-09. This report covers Claude Opus 5.5 and Claude Fable 5.2 at four
effort levels in Claude Code, and Gemini 4 Neon, Hydrogen, Argon and Carbon in
Antigravity. The Claude models were measured here and researched; the Gemini
models were placed from public evidence only, at the owner's request.

The routing change this report proposed was accepted by the owner on
2026-12-09 with three decisions and applied the same day. "Applied" below
says what went in.

## What ran

- **Research**, by three Opus 5.5 agents: Anthropic's own pages, independent
  leaderboards and practitioner reports for the Claude models, and the same
  for the Gemini models. Notes with source URLs and dates are in `research/`.
- **Benchmark**: whole `claude -p` sessions (Claude Code 2.1.340, Max
  sign-in, isolated from user settings, six tools, no subagents) on coding
  tasks with hidden checks. `plan.json` was written before the first measured
  session.

The benchmark stopped early. The plan was 112 sessions: eight arms on six new
hard tasks, then on the eight pilot tasks. **26 sessions finished, all on the
hard band.** The quota guard then stopped the run, because the 5-hour window
had gone from 22% to 81% in 35 minutes. The routine band never started, and
no second repeat was run. I did not resume it; see "Quota" below.

## Benchmark result

**Every finished session passed its hidden check: 26 of 26**, including Opus
5.5 at low effort on four of the six tasks. No session errored, hit the time
cap, used a second model or read outside its workspace. So the plan's ceiling
clause applies: these tasks do not separate the pairs on quality, and the
decision rests on time, cost and public evidence.

What the sessions do show is the price of each pair. Cost is Claude Code's
list-price figure, not what the subscription meters. Arms did not all get the
same tasks, because the run was cut off mid-shuffle, so read the per-task
table before the medians.

| Pair | Sessions | Median seconds | Median cost | Median output tokens |
| --- | --- | --- | --- | --- |
| Opus 5.5 low | 4 | 29 | $0.13 | 3,340 |
| Opus 5.5 medium | 4 | 104 | $0.41 | 11,862 |
| Opus 5.5 high | 4 | 123 | $0.52 | 14,459 |
| Opus 5.5 xhigh | 2 | 321 | $1.09 | 32,190 |
| Fable 5.2 low | 2 | 60 | $0.45 | 5,962 |
| Fable 5.2 medium | 3 | 72 | $0.47 | 6,667 |
| Fable 5.2 high | 3 | 215 | $1.26 | 19,434 |
| Fable 5.2 xhigh | 4 | 659 | $3.71 | 59,370 |

Seconds and cost per task (a dash means the cell did not run):

| Task | Opus low | Opus medium | Opus high | Opus xhigh | Fable low | Fable medium | Fable high | Fable xhigh |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| h1 billing | 21 s, $0.12 | 32 s, $0.16 | - | 57 s, $0.27 | 35 s, $0.30 | - | - | 130 s, $0.93 |
| h2 build cache | 15 s, $0.08 | - | 41 s, $0.23 | - | - | 46 s, $0.38 | - | 307 s, $1.99 |
| h3 allocator | 37 s, $0.15 | 73 s, $0.29 | 90 s, $0.35 | - | - | 72 s, $0.47 | 215 s, $1.26 | - |
| h4 ignore spec | 71 s, $0.31 | 135 s, $0.53 | 252 s, $1.00 | 584 s, $1.90 | - | - | - | 1,372 s, $6.24 |
| h5 async pool | - | 304 s, $0.59 | - | - | 86 s, $0.60 | - | 267 s, $1.53 | 1,011 s, $5.44 |
| h6 log stats | - | - | 155 s, $0.69 | - | - | 115 s, $0.86 | 175 s, $1.26 | - |

Read on the same task:

- **Opus effort.** Medium costs about 1.3 to 1.9 times low, high about 1.2
  to 1.9 times medium, and xhigh about 1.9 times high and 2.3 times as long.
  None of the steps bought a pass that the step below missed.
- **Fable against Opus.** Fable medium cost 1.25 to 1.65 times Opus high and
  finished in about the same time or less. Fable high cost 1.8 to 3.6 times
  Opus high.
- **Fable xhigh is the expensive pair.** It cost about 3.5 times Fable high
  and 3.3 times Opus xhigh on the same tasks. Four sessions were $14.60 of
  the run's $27.94, and one took 23 minutes.
- **The `--effort` flag works.** Output tokens rise with every step on both
  models.

Full tables are in `measurements.md`; `analysis.json` has the per-session
records.

### Quota

The 26 sessions cost $27.94 at list price ($6.67 for 14 Opus sessions, $21.26
for 12 Fable sessions). Over those 35 minutes the Max account's 5-hour window
rose 59 points, the weekly window 5 points (5% to 10%), and the Fable-only
weekly window 9 points (2% to 11%). Those figures include the Fable session
that ran the benchmark. As a rough rule on this plan, $1 of list-price work
is about two points of the 5-hour window.

Finishing the plan would have cost roughly another 10 weekly points to learn
more about tasks that already sit at the ceiling. That is not worth it.
Separating these pairs on quality needs harder tasks, not more sessions.

## Public evidence, Claude

Sources and exact figures: `research/claude-official.md`,
`research/claude-independent.md`.

- **Opus 5.5 gains most from low to medium.** Artificial Analysis's
  Intelligence Index gives 35, 48, 52, 58 and 59 from low to max, at $0.98,
  $2.45, $3.46, $6.05 and $10.04 per task. Anthropic's own data has low
  losing 13 to 34 points to medium on research and defect search, while
  staying close on SWE-bench Pro (87.4% against 92.8%). Anthropic names
  medium as the starting point and says it matches Opus 5 at high.
- **Fable 5.2 is already strong at low and flattens at high.** The same
  index gives 54, 56, 62, 62 and 65. On the Coding Agent Index in Claude
  Code it scores 48, 53, 58, 58 and 56: xhigh equals high at twice the cost,
  and max is worse because 13 to 16% of attempts time out. Anthropic says to
  start at high and use xhigh only where a gain is measured.
- **Fable at low or medium is about level with Opus at high.** Fable low
  scores 54 at $3.10 against Opus high at 52 and $3.46. One practitioner
  test on a real monorepo at matched medium went the other way: Opus passed
  44 of 52 runs against 40, at 0.6 times the cost, and Fable changed more
  than the ticket asked for.
- **Fable is rationed on Max.** It may use up to half the weekly limit and
  drains it faster than Opus. Anthropic publishes no ratio. The router reads
  quota per harness, so it cannot see the Fable-only window that CodexBar
  already reports (`claude-weekly-scoped-fable`).
- **Refusals.** Artificial Analysis records about 9% of Opus max and 6% of
  Fable xhigh coding attempts as refused or handed to an older Claude model,
  against 0 to 2% for the GPT and Gemini models. Security and biology work
  is where this bites.
- **Against the other lanes' models,** top-effort scores are close:
  Terminal-Bench 4.1 has Opus and Fable at 65.8%, GPT-6.2 Astra 62.1%, Sol
  61.5% and Neon 61.2%, with overlapping intervals. Sol reaches most of that
  for far less: Coding Agent Index 50 at $0.90 a task.

## Public evidence, Gemini

Sources and exact figures: `research/gemini.md`. The owner's three impressions
were checked against it.

Two facts first, both confirmed in T3 Code's Antigravity catalog on this
machine:

- **Argon is no longer a selectable model.** The catalog lists Neon, Carbon,
  Hydrogen and three Orchestrator modes, one of which is "Orchestrator
  (Argon)". Google deprecates Argon in the API on 2026-12-15 and sends its
  calls to Carbon. The proxy `writing` route in `router.yaml` still names
  `gemini-4-argon` as its primary.
- **There is a fourth model, Carbon,** Google's flagship and the one Argon
  traffic is redirected to.

| Impression | Verdict | Strongest evidence |
| --- | --- | --- |
| Neon is good for design, and sometimes as orchestrator | Partly supported | Best Gemini model for front-end work and the cheapest good one (WebDev Arena 1,759 at $2.44 against Opus 1,817 at $8.93), but human-preference boards rank it below Fable, Opus and the GPT-6.2 models, and DesignArena says its taste has not kept up. It is a strong reviewer: the highest bug-finding score on AI Coding Daily (9.92 of 10 against Opus high 8.37), and several practitioners use it to critique Claude-written code. As orchestrator, one measured test found less quota and time than Neon xhigh alone, no quality gain, and no saving against Neon high alone. |
| Argon is good for writing | Partly supported, and moot | Blind human votes put it level with Claude (Arena Creative Writing: Fable 1,525, Argon 1,521, Opus 1,518, Carbon 1,518). Model-judged boards put Opus well ahead with half the stock AI phrasing (EQ-Bench creative 2,055 against 1,755; long-form 84.6 against 80.9). Reviewers call Argon a strong structural editor and a weaker one-shot drafter. |
| Hydrogen is a strong implementer, less thorough than Opus 5.5 | Supported | On AI Coding Daily, Hydrogen high scores 84.8 at $0.45 and 3:41 a prompt, level with Neon medium (84.1) and close to Opus medium (87.4). On Bito's long sessions it falls behind Opus: 77.6% against 86.9% overall and 77.0% against 89.4% over 20 turns, with about 0.8 misleading claims per answer against 0.3. |

On thinking levels: **high is the knee for both Neon and Hydrogen.** Neon
scores 44, 55, 60 and 62 from low to xhigh on the Intelligence Index;
Hydrogen 27, 41, 51 and 54. Hydrogen uses about half of Neon's Antigravity
quota per task at the same level in one measured run. Google publishes no
per-model quota weights.

## Applied (2026-12-09)

The owner accepted the proposal with three decisions: Opus goes first for
writing, because the Claude plan has the most headroom; the Gemini models go
where the evidence puts them but none is left out, since the plan is paid for;
and Carbon replaces Argon everywhere. `POOL.md`, "Claude and Gemini native
lanes (2026-12-09)", is the record of the verdicts.

Native lanes, weakest to strongest. The first pair is preferred; the second
takes over under quota pressure.

| Lane | Takes | Preferred | Equivalent | Change |
| --- | --- | --- | --- | --- |
| `native_fast` | easy | Hydrogen medium | Sol low | Hydrogen replaces Neon low |
| `native_workhorse` | moderate | Sol medium | Hydrogen high | Hydrogen replaces Neon medium |
| `native_writing` (specialist) | creative prose, high-stakes writing | Opus 5.5 medium | Carbon medium | new |
| `native_design` (specialist) | design or review | Neon high | Opus 5.5 medium | new |
| `native_hard` | hard, careful moderate | Sol high | Opus 5.5 medium | unchanged |
| `native_frontier` | very hard, high harm | Opus 5.5 high | Sol xhigh | unchanged |
| `native_apex` | escalation only | Fable 5.2 high | none | new |

What each change rests on:

1. **Opus 5.5 stays at medium and high.** Every hard task passed at medium
   and below, and each step up cost 1.2 to 1.9 times more. Public evidence
   puts medium as its best value. `max` left its ladder.
2. **Fable 5.2 high is the top rung.** It equals Opus max on the Coding Agent
   Index at 60% of the cost. No rule maps to it, because the router cannot
   see the Fable-only weekly window and this run spent 9 points of it on
   twelve sessions. It is reached by escalation, or as the last fallback when
   no weaker pair is on the host. Fable xhigh and max get no lane.
3. **Hydrogen takes Neon's place in the two volume lanes.** Neon's low and
   medium are its weak settings. Hydrogen high matches Neon medium on coding
   at about half the quota. It stays out of the hard and careful lanes,
   where it trails Opus on long sessions.
4. **Neon high leads design and review.** Its evidence is strongest on review
   and critique. For visual design it is the best-value model, and Fable and
   Opus rank above it on taste boards; that placement is the owner's
   preference. A UI-building request is usually labelled `code-edit` and will
   not reach this lane. Catching those needs a new classifier criterion and a
   routing-eval replay, which costs Jev calls.
5. **Opus medium leads writing, with Carbon as the equivalent.**
   `everyday-polish` stays on the difficulty ladder: the 2026-10-31 test
   found Argon no better than the fast model there.
6. **Carbon replaces Argon in the proxy too.** The `writing` route, its
   quality lane and the allowed-model lists name `gemini-4-carbon` at medium,
   and `gemini-4-argon` left the pool. Carbon was not tested.
7. **Orchestration stays manual.** Antigravity's Orchestrator modes expose no
   effort option, so they cannot be lane pairs, and the one measured test
   shows no saving against Neon high alone.

### Code that went in

- **Specialist lanes** (`specialist: true` on a lane). They sit off the
  difficulty ladder: nothing falls through into them, escalation and the
  "Stronger" suggestion skip them, the signals proposal skips them, and they
  may reuse a pair a ladder lane holds. Without this, a coding thread
  escalating from `native_workhorse` would have landed in the writing lane.
- **`task_lanes`**, which maps the classifier's `task` answer to a specialist
  lane. It applies only when the matched rule would have used `native_fast`
  or `native_workhorse`, so hard, harm and careful rules keep their lanes.
  The policy's own `writing` rule could not be reused: it requires
  `has_tools: false`, which a native launch never satisfies.
- **JevBar's default catalog and target map** list the three new targets.

`uv run pytest -q` passes (1,453), as do `ruff`, `check-config` and JevBar's
108 Swift tests. Nothing was committed or deployed.

### Found on the way: the proxy serves no Gemini model

On 2026-12-09 the upstream proxy on the mini listed 63 models and none from
Google. So the proxy `writing` route had already been running on its
fallback, `glm-5.3`, and will keep doing so with Carbon as primary until the
proxy serves it. `upstream_id: gemini-4-carbon` is a guess at the name the
proxy will list; Argon was listed as `gemini-4-argon-high`.

### Still open

- **The Fable window.** Let a target name an extra CodexBar window
  (`claude-weekly-scoped-fable`) and take the higher of that and its
  harness's pressure. After that, Fable high can be weighed against Opus
  high for `native_frontier`.
- **Opus low for the lower lanes.** It passed four of four hard tasks at a
  median $0.13 and 29 seconds. The plan allows a lower-lane entry only after
  the routine band, which did not run. Eight sessions would settle it for
  about $1 at list price. Public data warns that low is weak on
  investigation and review.
- **Deployments.** The laptop's `router.local.yaml`, the mini and the Air
  still run the old lanes.

## Limits

- 26 sessions, one per cell, unbalanced across arms. Six tasks. No routine
  band. Clear differences only, and on quality there were none.
- The hard tasks were not hard enough. They were written by Opus 5.5 with
  reference solutions and trap patches, aiming for a level where a quick
  attempt passes about half. Every attempt passed. An Opus-written task set
  may also favour Opus; with no failures that cannot be seen either way.
- Nothing was measured on Codex or Antigravity, so no pair's standing
  against Sol, Neon, Hydrogen or Carbon rests on this run. Those placements
  rest on public evidence and keep the Native Pilot's provisional status.
- Public cross-vendor numbers disagree with each other in places, and some
  Coding Agent Index values were read from chart order. The research notes
  mark which.
- Latency ran at concurrency 3 on a shared subscription while the session
  that ran the benchmark was active.
- Cost is list price. The subscription's own meter was observed only as
  window percentages for the whole run.
- Long context, images, fast mode, per-turn effort changes and `max` effort
  were not tested.

## Artifacts

- `plan.json`: questions, arms, budget and decision rules, written before the run.
- `run.py`, `analyze.py`: the runner and the offline analysis. `run.py --mode run` spends Claude quota.
- `probes.json`: evidence that sessions were isolated from user settings.
- `tasks/`, `tasks_src/`, `build_tasks.py`, `validate_tasks.py`: the six hard tasks, their solutions and trap patches.
- `results/sessions.jsonl`, `results/quota.jsonl`, `results/preflight.jsonl`: per-session records, quota snapshots, preflight checks.
- `measurements.md`, `analysis.json`: tables from `analyze.py`.
- `research/`: the three research notes with sources.

Replies and final workspaces are in the git-ignored
`evals/.cache/claude-native-2026-12-09/`.
