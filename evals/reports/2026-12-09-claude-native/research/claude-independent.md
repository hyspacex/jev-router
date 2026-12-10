# Independent evidence: Claude Opus 5.5 and Claude Fable 5.2 for agentic coding

All pages read on 2026-12-09 unless noted. Vendor pages were skipped except where a leaderboard cites them. "Secondhand" means a third-party site quoting a primary source that I could not load directly.

Model releases (from the leaderboard pages): Opus 5.5 on 2026-09-22, Fable 5.2 on 2026-11-09, GPT-6.2 Sol and Astra on 2026-11-17, Gemini 4 Neon on 2026-11-18.

Naming note: Artificial Analysis (AA) and the Terminal-Bench board list a **Gemini 4 Neon xhigh** variant. The router only uses Neon at low, medium and high, but several leaderboards measured Neon at xhigh only.

---

## 1. Benchmark tables

### 1.1 Artificial Analysis Intelligence Index v5.0.2, per effort variant (most useful for effort curves)

The index covers 9 evaluations. Coding makes up 25% of it (FrontierCode-AA 2.0 and Terminal-Bench 4.x), and four of the evaluations are agentic. It is a general index, not a coding-only one. Cost per task is AA's weighted average API cost per index task. I read it from the "Cost per Intelligence Index Task" chart on each model page and checked it against values AA states in text: Opus low $0.98, Opus max $10.04, Fable max $26.54, Sol max $1.01, Astra max $4.00, Neon xhigh $6.44. Time is minutes per task. TTFAT is time to first answer token, which includes thinking. Speed is output tokens per second on the first-party endpoint, averaged over 5 days.

Sources:
- https://artificialanalysis.ai/models/claude-opus-5-5
- https://artificialanalysis.ai/models/claude-fable-5-2
- https://artificialanalysis.ai/models/gpt-6-2-sol
- https://artificialanalysis.ai/models/gpt-6-2-astra
- https://artificialanalysis.ai/models/gemini-4-neon

All were read on 2026-12-09. The pages give no evaluation date.

| Model | Effort | Index | Cost/task | Time/task (min) | TTFAT (s) | Output tok/task | Output tok/s |
|---|---|---|---|---|---|---|---|
| Claude Opus 5.5 | low | 35 | $0.98 | 2.9 | 5.41 | 19.1k | 109 |
| Claude Opus 5.5 | medium (API default) | 48 | $2.45 | 6.5 | 14.96 | 43.8k | 112 |
| Claude Opus 5.5 | high | 52 | $3.46 | 9.0 | 24.94 | 60.1k | 111 |
| Claude Opus 5.5 | xhigh | 58 | $6.05 | 15.4 | 70.69 | 103k | 112 |
| Claude Opus 5.5 | max | 59 | $10.04 | 24.5 | 319.39 | 173k | 118 |
| Claude Fable 5.2 | low | 54 | $3.10 | 5.4 | 8.38 | 35.9k | 111 |
| Claude Fable 5.2 | medium | 56 | $3.80 | 6.6 | 10.93 | 43.1k | 109 |
| Claude Fable 5.2 | high (API default) | 62 | $9.08 | 14.9 | 22.99 | 97.8k | 109 |
| Claude Fable 5.2 | xhigh | 62 | $14.83 | 24.3 | 62.06 | 162k | 111 |
| Claude Fable 5.2 | max | 65 | $26.54 | 41.1 | 228.65 | 274k | 111 |
| GPT-6.2 Sol | low | 41 | $0.18 | 1.6 | 2.21 | 5.98k | 61 |
| GPT-6.2 Sol | medium | 52 | $0.41 | 3.7 | 4.11 | 13.7k | 62 |
| GPT-6.2 Sol | high | 55 | $0.56 | 5.7 | 15.32 | 20.2k | 59 |
| GPT-6.2 Sol | xhigh | 56 | $0.65 | 6.4 | 43.02 | 24.3k | 63 |
| GPT-6.2 Sol | max | 57 | $1.01 | 10.9 | 115.42 | 40.4k | 62 |
| GPT-6.2 Astra | low | 46 | $0.66 | 2.3 | 3.75 | 5.22k | 38 |
| GPT-6.2 Astra | medium | 57 | $1.62 | 5.7 | 4.70 | 13.2k | 39 |
| GPT-6.2 Astra | high | 60 | $2.07 | 8.0 | 27.84 | 17.8k | 37 |
| GPT-6.2 Astra | xhigh | 62 | $2.52 | 9.7 | 61.60 | 22.2k | 38 |
| GPT-6.2 Astra | max | 62 | $4.00 | 17.6 | 207.30 | 41k | 39 |
| Gemini 4 Neon | low | 44 | $0.88 | 3.5 | 14.82 | 21.7k | 104 |
| Gemini 4 Neon | medium | 55 | $1.90 | 7.8 | 23.68 | 50k | 107 |
| Gemini 4 Neon | high | 60 | $3.74 | 14.5 | 29.32 | 90.2k | 104 |
| Gemini 4 Neon | xhigh | 62 | $6.44 | 24.3 | 56.58 | 142k | 97 |

List prices on the pages, input/output per 1M tokens: Opus $4/$20, Fable $8/$40, Sol $2/$10, Astra $8/$40, Neon $3/$15.

Caveats:
- Speed and time figures moved slightly between two reads on the same day, by about ±1 minute and ±5 tok/s. For example, a second read showed Neon xhigh at 25.4 min and 93 tok/s.
- Index history: at Opus 5.5's launch (index v4.3.2) AA reported 58 at max and 53.6 at high. The v5 launch article (2026-10-27) gave 58 at max and 35 at low. The page now shows 59 at max.
- AA's own Terminal-Bench 4.1 runs, max or top variant only (from the model pages): Opus 59.1%, Fable 61.6%, Sol 60.1%, Astra 64.6%, Neon (xhigh) 65.2%. AA's FrontierCode-AA 2.0 scores: Opus 46.9%, Fable 48.8%, Sol 44.4%, Astra 45.4%, Neon 44.4%.
- Credibility is high. These are independent runs, and 60% of v5 uses private datasets (https://artificialanalysis.ai/articles/artificial-analysis-intelligence-index-v5).

### 1.2 Artificial Analysis Coding Agent Index v2.1 (model inside its real harness)

The index is the mean of FrontierCode-AA 2.0 (132 tasks), Terminal-Bench 4.1 (66 tasks) and SWE-Atlas-QnA-AA (124 tasks), with 3 attempts per task. Cost is pay-per-token API cost per task. Time is agent wall time, excluding environment setup and verifier time.

Sources: https://artificialanalysis.ai/agents/coding-agents and https://artificialanalysis.ai/agents/coding-agents/claude-code, read 2026-12-09 from a cache of 2026-12-08/09. AA announced v2.1 around 2026-11-14.

I read the values from the chart labels in order. Every value I could check against text matched: Fable xhigh $15.47 and 53.3 min, Fable max $44.22 and 2.2 h, Opus max $12.61, Neon $6.86 and 30.5 min, Astra $5.12.

| Harness | Model | Effort | Index | Cost/task | Time/task |
|---|---|---|---|---|---|
| Antigravity CLI | Gemini 4 Neon | xhigh | 59 | $6.86 | 30.5 min |
| Claude Code | Claude Fable 5.2 | xhigh | 58 | $15.47 | 53.3 min |
| Claude Code | Claude Fable 5.2 | high | 58 | $7.51 | 31.3 min |
| Claude Code | Claude Opus 5.5 | max | 58 | $12.61 | ~1.1 h |
| Claude Code | Claude Fable 5.2 | max | 56 | $44.22 | 2.2 h |
| Codex | GPT-6.2 Astra | max | 53 | $5.12 | 25.1 min |
| Claude Code | Claude Fable 5.2 | medium | 53 | $2.89 | 15.1 min |
| Codex | GPT-6.2 Sol | xhigh | 50 | $0.90 | 12.6 min |
| Claude Code | Claude Fable 5.2 | low | 48 | $2.49 | 13.4 min |

Not listed as of 2026-12-09: Opus 5.5 below max, Sol at other efforts, Astra below max, and Neon below xhigh.

Component scores are secondhand. BetterToken (https://bettertoken.ai/en/blog/coding-agent-index-v2-1-fable-effort/, 2026-11-15) quotes AA:

| Configuration | FrontierCode-AA 2.0 | Terminal-Bench 4.1 | SWE-Atlas-QnA-AA |
|---|---|---|---|
| Fable 5.2 high | 49% | 64% | 62% |
| Fable 5.2 xhigh | 49% | 64% | 62% |
| Opus 5.5 max | 44% | 65% | 66% |

OrcaRouter (https://www.orcarouter.ai/blog/gemini-4-neon-coding-agent-index, secondhand) gives Neon xhigh at 43.0 / 65.2 / 67.7 and unrounded index scores of Neon 58.64, Fable 58.47, Opus 58.2 and Astra 53.47. The top three are within half a point of each other.

BetterToken also reports two things from AA:
- Fable max timed out on 16% of FrontierCode attempts and 13% of SWE-Atlas attempts. At xhigh the figures were 1% and 0%.
- The AA safety-refusal chart (Claude Code page) puts total refusal or fallback at roughly 8.8% for Opus 5.5 max and roughly 6.2% for Fable 5.2 xhigh. Other figures: Fable high about 5.6%, medium and low about 4.8–4.9%, Fable 5.1 max about 9.3%, Sol xhigh about 2.0%, Astra about 0.7%, Neon 0%. I read these from a stacked chart, so they are approximate. BetterToken quotes 9% fallback for Opus max and 6% for Fable xhigh. A refused attempt either falls back to an older Claude model (Opus 4.8 or Opus 5) or is blocked.

### 1.3 Terminal-Bench 4.1, official leaderboard

Source: https://www.tbench.ai/leaderboard, read 2026-12-09.

| Model | Effort | Harness | Accuracy | Total cost | Submitted |
|---|---|---|---|---|---|
| Copilot Fusion (top entry) | max | GitHub Copilot | 71.2% ± 2.9 | $2.0k | 2026-11-17 |
| Claude Opus 5.5 | max | Claude Code | 65.8% ± 3.1 | $4.7k | 2026-09-22 |
| Claude Fable 5.2 | max | Claude Code | 65.8% ± 2.8 | $16.5k | 2026-11-09 |
| GPT-6.2 Astra | max | Codex | 62.1% ± 2.3 | $1.4k | 2026-11-17 |
| GPT-6.2 Sol | max | Codex | 61.5% ± 2.8 | $0.3k | 2026-11-17 |
| Gemini 4 Neon | xhigh | Antigravity CLI | 61.2% ± 2.8 | $1.9k | 2026-11-18 |

The page does not mark which entries are verified. Submitters run their own entries, and the submission dates match vendor launch days, so these are probably vendor-submitted. There are only 66 tasks, and the confidence intervals overlap.

### 1.4 Vals.ai Terminal-Bench 4.0 (mini-SWE-agent, bash only, avg@3)

Source: https://www.vals.ai/benchmarks/terminal-bench-4, updated 2026-12-08.

| Model | Effort (Vals default) | Harness | Score | Cost/test | Tokens/test | Duration/test |
|---|---|---|---|---|---|---|
| Claude Fable 5.2 | high | mini-SWE-agent | 65.15% ± 5.31 | $14.56 | 20.62M | 55m07s |
| Claude Opus 5.5 | max | mini-SWE-agent | 65.15% ± 5.21 | $12.04 | 28.27M | 1h04m |
| GPT-6.2 Astra | not stated | mini-SWE-agent | 63.13% ± 5.58 | $4.69 | 3.10M | 34m17s |
| Gemini 4 Neon | not stated | mini-SWE-agent | 61.62% ± 5.63 | $6.42 | 16.34M | 36m06s |
| GPT-6.2 Sol | not stated | mini-SWE-agent | 60.61% ± 5.62 | $1.13 | 3.24M | 23m21s |

The effort labels come from the Vals model pages: Fable is run at "Compute Effort: high" and Opus at "Compute Effort: max". The page has a per-effort chart for Fable, Opus and Astra, but the values did not come through as text, so they are not recorded here. Vals is an independent runner, and its standard errors are about ±5 points, which means the top 8 are statistically close.

### 1.5 Vals Index and other Vals coding evals

Sources: https://www.vals.ai/models/anthropic_claude-fable-5-2 and https://www.vals.ai/models/anthropic_claude-opus-5-5, read 2026-12-09.

| Benchmark | Fable 5.2 (high) | Opus 5.5 (max) |
|---|---|---|
| Vals Index | 70.06% ± 1.18, #1 of 47, $17.94/test, 43m42s | 68.70% ± 1.24, #5 of 47, $24.77/test, 84m31s |
| Vibe Code Bench v1.1.1 | 83.52% (#1/55) | 78.49% (#7/55) |
| Code Migration v1.1 | 83.27% (#2/32) | 81.01% (#3/32) |
| SWE-bench Multimodal | 62.29% (#2/24) | 70.21% (#1/24) |
| ProgramBench | 19.00% (#1/68) | 18.50% (#2/68) |
| Terminal-Bench-Science | 60.00% | 50.00% |

The pages contain conflicting "update" figures. For example, the Opus update text says Vibe Code 90.29% and Terminal-Bench 4.0 61.62%. I used the results table, not the update text. Note that Opus is run at max and Fable at high, so Opus spends more per test despite its lower list price.

Vals effort study (https://www.vals.ai/blogs/reasoning-effort, 2026-11-03; Fable 5.2, Sol 6.2 and Neon were not tested):
- Opus 5.5 at its lowest setting kept 80% of its leaderboard score (−13.7 Vals Index points) at 16% of the cost.
- Across 56 model-benchmark pairs, a lower setting matched the top setting in 22. None scored significantly higher, and 33 scored significantly lower.
- Terminal-Bench 4 (+12.1 points) and Code Migration (+15.6 points) were among the benchmarks that gained most from higher effort.

### 1.6 ARC Prize (ARC-AGI)

Sources:
- https://arcprize.org/results/anthropic-claude-opus-5-5
- https://arcprize.org/leaderboard
- ARC Prize posts on X: https://x.com/arcprize/status/2102512140405866568 and https://x.com/arcprize/status/2119871080525373922

These are verified by ARC Prize. It is not a coding benchmark, but it has a clean per-effort curve for Opus.

| Model | Effort | ARC-AGI-1 | ARC-AGI-2 | ARC-AGI-3 (standard) | Cost |
|---|---|---|---|---|---|
| Opus 5.5 | low | 88.5% | 70.1% | — | not listed |
| Opus 5.5 | medium | 97.5% | 87.5% | — | not listed |
| Opus 5.5 | high | 98.5% | 93.3% | — | $0.41/task (v2), $0.16/task (v1) |
| Opus 5.5 | xhigh | 97.5% | 92.5% | — | not listed |
| Opus 5.5 | max | 97.5% | 91.7% | — | not listed |
| Fable 5.2 | not stated | 98.5% | 93.8% | 81.2% | $0.98/task (v2), $0.36/task (v1); v3 run $21.9K total |
| GPT-6.2 Astra | not stated | 98.5% | 95.8% | 70.3% | v3 $29.5K (column label ambiguous) |
| GPT-6.2 Sol | not stated | 97.5% | 85.8% | 54.9% | v3 $6.6K |
| Gemini 4 Neon | not stated | 98.5% | 93.8% | not listed | — |

The cost per task in the high row comes from the X post's headline result, which equals the high-effort score.

### 1.7 LMArena / Arena WebDev

Source: https://arena.ai/leaderboard/code/webdev, snapshot dated 2026-12-06 via search snippet.

| Model | Effort | Rating | Price column |
|---|---|---|---|
| Claude Fable 5.2 | xhigh | 1817 | $11.97 |
| Claude Opus 5.5 | max | 1817 | $8.93 |
| GPT-6.2 Astra | max | 1769 | $5.44 |
| GPT-6.2 Sol, Gemini 4 Neon | — | not in the snippet I could see | — |

Human-preference votes on one-shot web apps say little about agentic repo work. BenchLeader gives the 2026-12-06 rating as 1818 for both Claude models.

### 1.8 METR time horizon (secondhand)

This came from news and blog write-ups of METR's Q4 update around 2026-11-20. I could not load the primary page.

- Opus 5.5: 50% time horizon of about 39 h, 95% CI 12–1,253 h.
- GPT-6 Astra: about 40 h. That is the older model, not 6.2.
- Fable 5.2, GPT-6.2 Sol, GPT-6.2 Astra and Gemini 4 Neon: not listed as of 2026-12-09.

The confidence intervals are too wide to be useful for routing.

Source: https://nglobenews.com/en/article/us-metr-ai-time-horizon-40-hours-2026-11-22

### 1.9 Epoch AI

Sources: https://epoch.ai/models/claude-fable-5-2 and https://epoch.ai/models/claude-opus-5-5.

- ECI: Fable 5.2 is 173, ranked #1 of 248. Opus 5.5 is 168, ranked #6 and tied with GPT-6.1 Sol and GPT-6.2 Sol.
- MirrorCode: Fable 99%, Opus 96%.
- Epoch does not show per-benchmark effort settings or dates. Epoch has not run SWE-bench Verified since June 2026.

### 1.10 OpenRouter measured latency and throughput (live routing data, past few days)

Sources: https://openrouter.ai/anthropic/claude-fable-5.2/performance, …/claude-opus-5.5/performance, /openai/gpt-6.2-sol, /openai/gpt-6.2-astra and /google/gemini-4-neon, read 2026-12-09.

"Latency" is the per-provider column on OpenRouter. These figures are across all effort settings, not per effort.

| Model | First-party latency | First-party throughput | Fast tier |
|---|---|---|---|
| Opus 5.5 | 2.37 s | 84 tok/s | 1.28 s, 209 tok/s at 2x price |
| Fable 5.2 | 4.59 s | 81 tok/s | 1.97 s, 162 tok/s at 2x price |
| GPT-6.2 Sol (OpenAI) | 2.33 s | 44 tok/s (Vertex 67 tok/s) | Fast 109 tok/s, Ultrafast 124 tok/s |
| GPT-6.2 Astra (OpenAI) | 4.35 s | 30 tok/s (Vertex 51 tok/s) | Ultrafast 85 tok/s at 3x price |
| Gemini 4 Neon (AI Studio) | 3.74 s | 78 tok/s | Priority 111 tok/s |

OpenRouter usage, secondhand from The Register and i10x: Opus 5.5 was the most-used US model on OpenRouter in the week to 2026-12-03, at 7.31T tokens. I found no usage share for Fable 5.2. The OpenRouter page for Fable 5.2 says Anthropic's retention policy does not allow zero data retention.

### 1.11 Sources that did not list these models (as of 2026-12-09)

- SWE-bench Verified and bash-only (swebench.com): the 2026 models are not listed. The page did not render, and searches show the latest bash-only table is topped by older Claude 4.5 entries.
- Scale SWE-Bench Pro V2 (https://labs.scale.com/leaderboard/swe_bench_pro_public_v2): Opus 5.5, Fable 5.2, GPT-6.2 Sol/Astra and Gemini 4 Neon are not listed. The newest Anthropic entries are Opus 5 and Fable 5.1. A contamination issue has also been reported ("#93: .git history exposes the gold commit").
- Aider Polyglot: the official board has not been maintained since November 2025.
- LiveCodeBench (Vals): archived as saturated, with Fable 5.1 as the last model run.
- LiveBench: I found no score that includes Fable 5.2. An aggregator lists Opus 5.5 Agentic Coding at 71.7% (2026-10-05, unverified).
- METR: Fable 5.2 is not listed.
- Zvi: I could not find the primary post, only a secondhand summary.
- Latent Space: I found nothing with measurements.

---

## 2. Practitioner write-ups (ranked below the leaderboards; small samples)

| Source | Setup | Finding |
|---|---|---|
| paddo.dev, 2026-11-10/18 (https://paddo.dev/blog/fable-5-2-vs-opus-5-5/) | 17 real merged changes from a 3,700-file TypeScript monorepo, 52 runs per model, both at **medium**, Claude Code 2.1.321 | Opus 44/52 passed, Fable 40/52. Fable cost $127.93 vs Opus $78.44 (1.6x). Fable made an unrequested but correct extra change in 6 of 8 runs on one bug. When reviewing Opus's fix, Fable flagged the gap 4/4 times, Opus 1/4. 86 Fable runs used 36% of a $200 plan's weekly Fable allowance. |
| wmedia.es, 2026-11-12 (https://wmedia.es/en/tips/claude-code-fable-5-2-effort-level) | Fable 5.2 only, 3 PHP tasks with 88 hidden tests, 2 runs per task per effort level, Claude Code v2.1.322 | All effort levels passed 100%. Median cost per run: low $0.52, medium $0.49, high $0.76, xhigh $3.12. Median API time: 69 s, 66 s, 104 s, 503 s. Thinking tokens: 709, 1,010, 3,588, 26,687. xhigh cost 7.4x medium and took 8.9x as long. One xhigh run took 20 minutes. Cites an earlier test where Opus 5.5 xhigh cost about 3x medium. |
| Aditi Gupta, dev.to, 2026-12-02 (AI-assisted post; https://dev.to/aditi_gupta_8d81622a592aa/claude-fable-52-vs-opus-55-for-coding-when-to-use-each-n0i) | Single runs: 3 one-shot games and 1 planted bug | Default efforts (Fable high, Opus medium): Fable $4.83 vs Opus $0.63, 3.9x the output tokens, both 3/3. At matched medium, Fable cost about 2.3x Opus. Both fixed the bug. Fix time was 42 s for Fable vs 28 s for Opus. |
| Simon Willison, 2026-11-10 and 2026-11-24 (https://simonwillison.net/2026/Nov/24/llm-inflection-points/) | Qualitative | Calls Opus 5.5 "cheap Fable". Built a complex three.js demo with Fable at medium. Highlights a prompting-guide tip: saying "this codebase is yours" makes Fable merge duplicate code about half the time, against under a tenth without it. |
| Zvi, via secondhand summary (https://agihunt.info/en/p/1a1e61ac0016a9435042319d8ac) | Qualitative | Fable 5.2 is "indistinguishable from Opus 5.5 for daily use" but is the tool for hard or long tasks. |
| anthropics/claude-code GitHub issues | Anecdotes | #113915: Fable adds limits and rules it was told not to, rebuilds beside working code, and buries decisions in long reports. #112442: Opus 5.5 at high worked over an hour on about 6% of the 5-hour allowance, while Fable 5.2 used the whole allowance in 60–90 minutes. #101937: Opus 5.5 usage drained fast from around 2026-10-13. #99572: claimed Opus 5.5 quality regression (title only). |

---

## 3. Answers to the five questions

### Q1. Ranking on agentic coding benchmarks

The two Claude models are effectively tied with each other at the top, and Gemini 4 Neon is also tied with them on AA's harness index.

- **AA Coding Agent Index v2.1** (each model in its own harness, top variant): Neon xhigh 59 (58.64), Fable xhigh 58 (58.47), Fable high 58, Opus max 58 (58.2), Astra max 53, Sol xhigh 50.
- **Mix of strengths:** Fable leads FrontierCode 49% vs 44%. Opus leads SWE-Atlas-QnA 66% vs 62%. They are within 1 point on Terminal-Bench 4.1.
- **Terminal-Bench 4.1 official:** Opus max and Fable max both 65.8% in Claude Code. Astra max 62.1%, Sol max 61.5%, Neon xhigh 61.2%. The confidence intervals overlap.
- **Vals Terminal-Bench 4.0** (same bash-only harness for all): Fable (high) 65.15% and Opus (max) 65.15%, then Astra 63.13%, Neon 61.62% and Sol 60.61%, with SE about ±5.
- **Vals coding evals:** Fable leads Vibe Code Bench (83.5 vs 78.5), Code Migration and ProgramBench. Opus leads SWE-bench Multimodal (70.2 vs 62.3).
- **AA Intelligence Index** (broad, at top effort): Fable 65, then Astra 62 and Neon 62 (xhigh), Opus 59 and Sol 57.

### Q2. What effort buys

**Opus 5.5** (AA Intelligence Index):

| Effort step | Index change | Cost change |
|---|---|---|
| low → medium | +13 | 2.5x |
| medium → high | +4 | 1.4x |
| high → xhigh | +6 | 1.7x |
| xhigh → max | +1 | 1.7x; TTFAT 71 s → 319 s; output tokens 103k → 173k |

The curve bends at xhigh. Max adds almost nothing.
- On ARC-AGI-2, Opus peaks at **high** (93.3), and xhigh (92.5) and max (91.7) score slightly lower.
- Vals reports Opus's lowest setting keeps 80% of the score at 16% of the cost.

**Fable 5.2** (AA Intelligence Index):

| Effort step | Index change | Cost change |
|---|---|---|
| low → medium | +2 | 1.2x |
| medium → high | +6 | 2.4x |
| high → xhigh | 0 | 1.6x |
| xhigh → max | +3 | 1.8x |

The Coding Agent Index curve in Claude Code is low 48 ($2.49, 13 min), medium 53 ($2.89, 15 min), high 58 ($7.51, 31 min), xhigh 58 ($15.47, 53 min), max 56 ($44.22, 2.2 h).

The curve flattens at **high**. Max is worse on coding, because it times out on 13–16% of attempts.

Fable's low and medium settings are already strong: 54 and 56 on the Intelligence Index, against Opus at 35 and 48. Practitioner data agrees. On well-specified tasks, low through xhigh all passed (wmedia), and xhigh cost 7.4x medium.

**GPT-6.2 Sol** (AA Intelligence Index):
- 41 → 52 → 55 → 56 → 57 from low to max.
- The curve flattens after **medium or high**, and every Sol setting is cheap: $0.18 to $1.01 per task.
- On the Coding Agent Index, Sol xhigh scores 50 at $0.90 and 12.6 min.

**GPT-6.2 Astra** (AA Intelligence Index):
- 46 → 57 → 60 → 62 → 62 from low to max.
- The curve flattens at **xhigh**, and max adds only time (TTFAT 62 s → 207 s).

**Gemini 4 Neon** (AA Intelligence Index):
- 44 → 55 → 60 → 62 from low to xhigh.
- Gains are still +5 at medium → high and +2 at high → xhigh. Neon has no max level.

Neon in the router uses low, medium and high only. Its coding-agent results were measured at xhigh only.

### Q3. Fable at low or medium vs Opus at high or xhigh

All comparisons use AA's Intelligence Index, cost per task and minutes per task.

| Fable 5.2 | Opus 5.5 | Result |
|---|---|---|
| low: 54, $3.10, 5.4 min | high: 52, $3.46, 9.0 min | Fable low is better, about 10% cheaper and 40% faster. |
| medium: 56, $3.80, 6.6 min | high: 52, $3.46, 9.0 min | Fable medium is +4 points for 10% more cost and is faster. |
| medium: 56, $3.80, 6.6 min | xhigh: 58, $6.05, 15.4 min | Opus xhigh is +2 points at 1.6x the cost and 2.3x the time. Fable medium wins on points per dollar and points per minute. |
| high: 62, $9.08, 14.9 min | max: 59, $10.04, 24.5 min | Fable high is better, cheaper and faster. |

Coding-specific sub-scores (secondhand from goremy.ai, citing AA) compare Fable medium with Opus high:
- FrontierCode-AA 2.0: 41.3% vs 35.9%
- Terminal-Bench 4.0: 55.1% vs 56.6%
- AA Engineering index: 65 vs 58

Coding Agent Index in Claude Code:
- Fable medium scores 53 at $2.89 and 15 min.
- Fable high scores 58 at $7.51 and 31 min. That matches Opus max (58) at 60% of the cost and about half the time.
- AA has not published Opus 5.5 at high or xhigh on this index, so there is no direct comparison.

The counter-evidence comes from practitioners. On real monorepo tasks with both models at medium (paddo, 52 runs), Opus passed more runs (44 vs 40) at 0.6x the cost. Fable's extra changes were sometimes correct but went beyond the ticket.

Overall, the benchmarks favour Fable at low or medium over Opus at high on both cost and time. Opus xhigh buys a small gain at a much higher cost and time. The one realistic-repo test at matched medium favours Opus. The sample is small.

### Q4. Speed

- **Output tokens per second, first party (AA):** Opus 109–118, Fable 109–111, Neon 97–107, Sol 59–63, Astra 37–39.
- **Output tokens per second, OpenRouter (live mixed traffic):** Opus 84, Fable 81, Neon 78, Sol 44, Astra 30. Fast tiers: Opus 209 and Fable 162, both at 2x price.
- **Time to first answer token, including thinking (AA):**

  | Effort | Opus 5.5 | Fable 5.2 | Sol | Astra | Neon |
  |---|---|---|---|---|---|
  | low | 5 s | 8 s | 2 s | 4 s | 15 s |
  | medium | 15 s | 11 s | 4 s | 5 s | 24 s |
  | high | 25 s | 23 s | 15 s | 28 s | 29 s |
  | xhigh | 71 s | 62 s | 43 s | 62 s | 57 s |
  | max | 319 s | 229 s | 115 s | 207 s | — |

- **Plain latency (OpenRouter, across efforts):** Opus 2.4 s, Fable 4.6 s, Sol 2.3 s, Astra 4.4 s, Neon 3.7 s.
- **Agentic wall time per task (AA Coding Agent Index):** Sol xhigh 12.6 min, Fable low 13.4, Fable medium 15.1, Astra max 25.1, Neon xhigh 30.5, Fable high 31.3, Fable xhigh 53.3, Opus max about 1.1 h, Fable max 2.2 h.
- **Agentic wall time per task (Vals Terminal-Bench 4.0):** Sol 23 min, Astra 34 min, Neon 36 min, Fable (high) 55 min, Opus (max) 64 min.

Claude models emit tokens fastest but use many more of them. Opus max produces 173k output tokens per AA task, against Sol max at 40k. The GPT models therefore finish agentic tasks sooner despite their lower throughput.

### Q5. Weaknesses that matter for routing

- **Effort at the top is counter-productive.**
  - Fable max times out on 13–16% of AA coding attempts and scores lower than xhigh (56 vs 58).
  - Opus max adds 1 index point at 1.7x the cost and 4.5x the TTFAT.
  - One Fable xhigh run in the wmedia test took 20 minutes and 32 turns.
- **Safety fallback and refusals on benign coding work.**
  - AA records roughly 9% of Opus max and roughly 6% of Fable xhigh coding attempts as refused or handed to a fallback model. GPT models are at 0.7–2% and Neon at 0%.
  - When a request is flagged, Claude Code falls back to an older model (Opus 4.8 or Opus 5) and stays there until `/model` is run (paddo).
  - Refusals return HTTP 200 (secondhand, oakgen), so error monitoring can miss them.
- **Over-engineering and over-scoping by Fable.**
  - paddo: unrequested changes in 6 of 8 runs on one bug.
  - GitHub #113915: Fable adds its own limits and rules and rebuilds beside working code.
  - Anthropic's own guide needs a "this codebase is yours" prompt to change refactor behaviour (Simon Willison).
- **Early turn endings.** Secondhand reports say Fable sometimes ends a turn with a "what remains" list, more often at low and medium effort.
- **Quota burn and rate limits.**
  - Fable uses subscription limits fast: 36% of a weekly allowance for 86 runs (paddo), and a full 5-hour window in 60–90 minutes (#112442).
  - Its API tier limits are reportedly lower than Opus's (secondhand).
  - Opus 5.5 also had a usage-drain complaint around 2026-10-13 (#101937).
- **Regressions.**
  - One GitHub issue claims Opus 5.5 regressed to Opus 5 quality (#99572, unverified).
  - BridgeMind tracking cited by digintoai kept Opus 5.5 within 90–110% of its launch score.
  - I found no independent evidence of a Fable 5.2 regression against Fable 5.1. Both Vals and AA show Fable 5.2 ahead of 5.1.
- **Data retention.** OpenRouter shows Fable 5.2 as having no zero-data-retention option.

---

## 4. What this implies for routing (interpretation, separate from the facts above)

1. **Fable 5.2 never needs max for coding, and rarely needs xhigh.** On the Coding Agent Index, high equals xhigh at half the cost and about 60% of the time. Treat Fable max as off.
2. **Fable low or medium is a cost-competitive substitute for Opus high.** On AA's numbers, Fable low or medium is as good or better, costs about the same or less, and runs faster. The one real-repo test at matched medium favoured Opus on pass rate and cost, so measure on your own tasks before moving the Opus-high lane wholesale.
3. **Opus 5.5 is best at medium to xhigh.** Max is a poor buy (+1 point for 1.7x). The jump from high to xhigh (+6 points) is the last step that pays.
4. **Sol owns the cheap and fast lane.** Sol medium or high reaches 52–55 at $0.41–0.56 per task, and Sol xhigh reaches Coding Agent Index 50 at $0.90 and 12.6 min. Claude models cost 3–15x more per point on these benchmarks. Astra is the cheapest route to near-top scores (Intelligence Index 62 at xhigh for $2.52) but has the slowest streaming (about 38 tok/s).
5. **Neon at high is roughly Opus xhigh on the Intelligence Index** (60 vs 58) at about 60% of the cost. Neon's top coding-agent score came from xhigh in Antigravity CLI. A secondhand report puts Neon in Claude Code at 38.9, so its scores may not carry over to another harness.
6. **Route security-adjacent and biology-adjacent coding away from Claude, or expect a silent fallback to an older model.** Watch for refusals hidden behind HTTP 200 responses.
7. **For subscription-backed Claude Code, Fable's quota burn is a real constraint.** Prefer Opus for long sessions on a plan, and keep Fable for hard tasks or for review. Fable caught Opus's missed bug 4/4 times in one test.

Evidence strength:
- Artificial Analysis is strong: independent, and covers all effort levels for the Intelligence Index.
- The Coding Agent Index has full effort data only for Fable.
- Vals and Terminal-Bench give top-effort numbers only, and their error bars swallow the top-five gaps.
- Practitioner tests are small-sample (1–52 runs) and mostly at a single effort level.
- I found no independent Opus 5.5 effort sweep on an agentic coding benchmark. That is the largest gap.
