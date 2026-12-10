# Opus 5.5 and Fable 5.2: what first-party sources say (researched 2026-12-09)

Confidence labels:
- **OP**: official-primary. Anthropic, OpenAI or Google's own announcement, system card, docs page or help article.
- **OS**: official-secondary. An official page quoting another official source.
- **U**: unverified.

Page dates are the publication or update date shown on the page. Where a page shows none, the row says "undated (live 2026-12-09)".

Source key, used in the tables below:

| Key | URL | Date |
|---|---|---|
| O-ANN | https://www.anthropic.com/claude-opus-5-5 | 2026-09-22 |
| O-CARD | https://www-cdn.anthropic.com/fc1b44717c85dc068bc6ba5024219938094694bd/Claude%20Opus%205.5%20System%20Card.pdf | 2026-09-22 |
| O-NEW | https://platform.claude.com/docs/en/models/opus-5-5/whats-new-opus-5-5 | undated (live) |
| O-PROMPT | https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-5 | undated (live) |
| O-CL | https://claude.com/changelog/claude-opus-5-5 | 2026-09-22 |
| F-ANN | https://www.anthropic.com/claude-fable-and-mythos-5-2 | 2026-11-09, amended 2026-11-11 |
| F-PAGE | https://www.anthropic.com/claude/fable | undated (live) |
| F-CARD | https://www.anthropic.com/claude-fable-5-2-mythos-5-2-system-card (PDF) | 2026-11-09 |
| F-OV | https://platform.claude.com/docs/en/models/fable-5-2/overview | undated (live) |
| F-MIG | https://platform.claude.com/docs/en/models/fable-5-2/migration-guide | undated (live) |
| F-PROMPT | https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-fable-5-2 | undated (live) |
| EFFORT | https://platform.claude.com/docs/en/build-with-claude/effort | undated (live) |
| COST | https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence | undated (live) |
| CC-MODEL | https://code.claude.com/docs/en/model-config | undated (live) |
| CC-FAST | https://code.claude.com/docs/en/fast-mode | undated (live) |
| CC-COSTS | https://code.claude.com/docs/en/costs | undated (live) |
| HC-FABLE | https://support.claude.com/en/articles/15424964-claude-fable-models-on-your-plan | 2026-11-09 |
| HC-OFFER | https://support.claude.com/en/articles/17506494-claude-fable-5-2-launch-offers | ~2026-11-09 |
| HC-MAX | https://support.claude.com/en/articles/11049741-what-is-the-max-plan | 2026-10-30 |
| HC-CC | https://support.claude.com/en/articles/11145838-use-claude-code-with-your-pro-or-max-plan | "updated today" |
| PRICING | https://claude.com/pricing | undated (live) |
| OAI | https://openai.com/index/introducing-gpt-6-2-astra-sol/ | 2026-11-17 (per system card) |
| OAI-SC | https://deploymentsafety.openai.com/gpt-6-2-astra-sol | 2026-11-17 |
| G-CARD | https://deepmind.google/models/model-cards/gemini-4-neon/ | 2026-11-18 |
| G-BLOG | https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-neon/ | 2026-11-18, updated 2026-11-23 |
| G-EVAL | https://storage.googleapis.com/deepmind-media/gemini/gemini_4_neon_model_evaluation.pdf | Nov 2026 |

---

## Q1. Release dates and positioning

| Claim | Figure | Conditions | Source | Conf. |
|---|---|---|---|---|
| Opus 5.5 release | 2026-09-22 | First model in the Claude 5.5 family | O-ANN, O-CARD, O-CL | OP |
| Opus 5.5 positioning | "performs at the level of Claude Fable 5.1 on most work"; about 40% cheaper to run than Opus 5 "on typical workloads at default settings" | | O-ANN | OP |
| Opus 5.5 docs tagline | "For long-running agentic coding and knowledge work" | | O-NEW | OP |
| Fable 5.2 release | 2026-11-09 | Ships together with Mythos 5.2, the same model with looser safeguards | F-ANN, F-OV, F-CARD | OP |
| Fable 5.2 positioning | "Our most capable model for technical work"; "For demanding reasoning and long-horizon agentic work" | | F-PAGE, F-OV | OP |
| Anthropic's own routing advice | "For most coding and knowledge tasks, we recommend that users start with Claude Opus 5.5, our strongest daily driver", then move up to Fable when needed | | F-ANN; also F-PAGE FAQ | OP |
| Default-model advice | "For most agent workloads, start with Claude Opus 5.5 at `medium`" | | COST | OP |
| Models-overview comparison | Both models: 1M context, 128K output, adaptive thinking always on, latency "Moderate", knowledge cutoff Jun 2026. Default API effort is `high` for Fable 5.2 and `medium` for Opus 5.5 | | F-OV | OP |
| Fable 5.2 retirement | Not sooner than 2027-11-09 | | F-OV | OP |

## Q2. Anthropic's benchmark numbers

### Headline tables (system cards)

| Benchmark | Opus 5.5 | Fable 5.2 | Effort and conditions | Source | Conf. |
|---|---|---|---|---|---|
| SWE-bench Pro | 89.9% | 93.0% | Card default is max effort, adaptive thinking, average of 5 trials. Fable 5.1: 81.2%. Opus 5: 79.2% | O-CARD 8.1/8.2, F-CARD 8.1 | OP |
| SWE-bench Multilingual | 93.9% | 96.6% | As above | O-CARD, F-CARD | OP |
| SWE-bench Multimodal | 61.4% | 74.1% | As above | O-CARD, F-CARD | OP |
| SWE-bench Verified | not reported | not reported | The Opus 5.5 card reports "three variants" (Pro, Multilingual, Multimodal) and drops Verified | O-CARD 8.2 | OP (absence) |
| Terminal-Bench 4.0 | 66.4% (66.36%), ±2.6 SE | 67.6%, ±1.8 SE | Claude Code `--bare`. Opus 5.5 at **xhigh** (64.8% at max, "within noise"). Fable 5.2 at **max**, no internet, safeguards on, 2.5% of requests fell back to another model | O-CARD 8.5, F-CARD 8.5 | OP |
| Terminal-Bench-Science 0.1 | 58.7% | 74.6% | Fable 5.2 at max in Claude Code `--bare` (Mythos 5.2: 75.3%) | O-CARD, F-CARD 8.6 | OP |
| FrontierCode 2.0 (Cognition) | 45.5% (best, at max; $12.82/task) | 49.1% (best, at xhigh) | Each model's best effort. Claude models run in Claude Code | F-CARD 8.4 | OP |
| FrontierCode v1.1 Main | 54.6% best at **medium**; 54.4% at max | — | The card says scores "decline above medium effort but mostly recover at max", because grading penalises out-of-scope changes | O-CARD 8.4 | OP |
| FrontierSWE v2 (Proximal) | 62.3% | 69.9% | Max effort in Proximal's own harness; 20-hour budget per trial | F-CARD 8.7 | OP |
| DeepSWE v1.1 | 74.2% | 74.3% | 5 trials | O-CARD 8.3, F-CARD 8.3 | OP |
| CursorBench 4.0 | 57.8% max | 60.0% max | Run by Cursor. Cursor says part of Fable's score comes from harness improvements, so the two may not be comparable | O-CARD, F-CARD 8.8 | OP |
| OSWorld 2.1 | 81.8% (partial credit) on the Opus page; 87.2% on the Fable page | 89.3% | Fable page: "offline set, partial", 108 tasks. The two Opus figures likely come from different task sets | O-ANN, F-CARD 8.1 | OP (conflict noted) |
| ARC-AGI-3 | not found | 79.26% Standard / 97.72% Provider Adapter at **high**; 65.66% / 94.90% at **max** | Verified by the ARC Prize Foundation. High beat max | F-CARD 8.15 | OP |
| HLE with tools | 67.7% | 74.2% | Max effort, 980k task budget | O-CARD, F-CARD | OP |
| HLE no tools | 64.4% | 73.2% | | O-CARD, F-CARD | OP |
| GPQA | not found | not found | Neither card's capability table includes it | — | — |
| Remote Labor Index | 21.3% | 41.3% | Default effort settings | F-CARD | OP |
| AutomationBench | 42.5% (Fable card) / 40.0% (Opus card) | 51.4% | | F-CARD, O-ANN | OP |
| GDPval-AA v2.1 Elo | 1866 | 1831 | Opus leads | F-CARD | OP |
| Long-horizon example | 0.26 completion at 18 h, 0.27 at 30 h | ~0.86 at 18 h, done by 30 h | Fermat's Last Theorem in Lean with ~1,000 agents. Values read from chart labels | F-ANN | OP (approx.) |

### Score against effort and cost (what matters for routing)

| Model | Benchmark | low | medium | high | xhigh | max | Source | Conf. |
|---|---|---|---|---|---|---|---|---|
| Fable 5.2 | FrontierCode 2.0 score | 34.2% | 37.6% | 45.3% | **49.1%** | 45.7% (44.4% if the 22 timeouts count as zero) | F-CARD 8.4 | OP |
| Fable 5.2 | FrontierCode 2.0 cost per task | $2.10 | $2.48 | $6.72 | $14.19 | $44.70 | F-CARD 8.4 | OP |
| Fable 5.2 | CursorBench 4.0 | 53.2% | 54.8% | 56.9% | 56.3% | 60.0% | F-CARD 8.8 | OP |
| Fable 5.2 | CursorBench output tokens per task | — | — | ~99,000 | — | ~353,000 | F-CARD 8.8 | OP |
| Opus 5.5 | CursorBench 4.0 | — | 52.5% (~$3/task) | 56.0% (~$4/task) | 56.0% | 57.8% | O-CARD | OP |
| Opus 5.5 | SWE-bench Pro subset (478 problems) | 87.4%, $0.11 | 92.8%, $0.21 | 95.3%, $0.29 | 96.7% (1 run), $0.74 | — | COST | OP |
| Fable 5.2 vs Opus 5.5 | SWE-bench Pro (463 problems, cost per solved task) | Fable 94.6%, $0.39 | Opus 93.1%, $0.22 | Fable 96.3%, $1.39; Opus 95.5%, $0.30 | Opus 96.5%, $0.75 | — | COST | OP |
| Fable 5.2 | DeepResearch Bench II rubric score | 54.5%, $1.49 | 55.0%, $2.16 | 57.7%, $4.82 | — | — | COST | OP |
| Opus 5.5 vs Fable 5.2 | Internal agentic-coding benchmark | — | Opus 86.6%, $0.84/attempt; Fable 88.9% (1 run), $1.34/attempt | — | — | — | COST | OP |
| Opus 5.5 | Terminal-Bench 4.0 | — | — | — | 66.4% | 64.8% | O-CARD | OP |

Other effort comparisons from COST (all OP):
- Opus 5.5 at `low` against `medium`:
  - DRACO: −13.3 points, 84% less time.
  - HLE: −3.4 points, 30% less time.
  - Physics set: −14.0 points, 47% less time.
  - Defect search: −34 points, about one-fifth of the cost.
- Fable 5.2 at `low` against `high` on defect search: −4.3 points, 37% less cost.
- Fable 5.2 at `low` through `high` on defect search: 1.6 to 5.9 points above Opus 5.5 at `high`, for 1.5 to 2.4 times the cost.
- DeepResearch Bench II: Fable 5.2 cost 2.9 times as much as Opus 5.5 and scored 1.9 points lower.
- Run at `low`, then re-run failures at `high` (Opus 5.5): this matched the all-`high` pass rate at about 40% lower cost.
- `max_tokens` at each model's default effort:
  - Fable 5.2 at 16,384: 85% of attempts hit the cap, 20.3% of tasks solved.
  - Fable 5.2 at 64,000: 2% hit the cap, 77.4% solved.
  - Opus 5.5 at 16,384: 57.6% solved. At 64,000: 75.6% solved.

Announcement-page effort claims (F-ANN, OP):
- FrontierCode 2.0: Fable at High is "about the same as Opus 5.5's best score (45.3% vs. 45.5%)", at roughly half the cost per task.
- WANDR: Fable at Medium matches Opus 5.5's top score (72.3%) at about 40% of the cost.
- HLE: Fable at Low matches Opus 5.5's top score for under a tenth of the cost.

## Q3. Effort guidance

| Claim | Figure / quote | Conditions | Source | Conf. |
|---|---|---|---|---|
| Fable 5.2 starting point | "Start with `high`. Most of the gain in capability is already present at `high`, and above it, gains are uneven and depend on the task" | API | EFFORT | OP |
| Fable 5.2 xhigh | Use for the "hardest long-running coding and agentic work, where you've measured a gain". It "raised scores slightly on Anthropic's internal coding evaluations and used many more tokens" | | EFFORT, F-PROMPT | OP |
| Fable 5.2 max | "Reserve `max` for measuring the model's ceiling". It "runs slower and costs more than at `xhigh`, often for only a small gain". Turns "use many more tokens than at `xhigh`" | | EFFORT, F-PROMPT | OP |
| Fable 5.2 low and medium | `low` suits quick, well-specified, high-volume work and subagents. On coding it "scored close to what Claude Fable 5.1 did at higher effort". `medium` suits "interactive coding, chat, and everyday knowledge work". `high` turns "take noticeably longer to finish than at `medium`" | | F-PROMPT | OP |
| Fable 5.2 thinks almost always at high+ | "At `high` and above, the model thinks before almost every reply, including a reply to a greeting." A prompt asking it to skip deliberation does not stop thinking at `medium` and above | | F-PROMPT, F-MIG | OP |
| Fable 5.2 subagents | At `xhigh` and `max`, inside an agentic coding product, it starts subagents to review its own work. "Subagents can account for a large part of what a session costs" | | F-MIG, F-PROMPT | OP |
| Opus 5.5 starting point | Start at `medium`, the default. `xhigh`/`max` only where measured | | O-PROMPT, EFFORT | OP |
| Opus 5.5 medium vs Opus 5 high | "Claude Opus 5.5 at `medium` matches or exceeds Claude Opus 5 at `high` on coding and knowledge-work evaluations, and on several coding evaluations `low` comes close to it at much lower cost" | Anthropic testing | O-PROMPT | OP |
| Opus 5.5 thinks more per level | "At a given level, Claude Opus 5.5 tends to think more per turn than Claude Opus 5, especially at `xhigh` and `max`" | | O-PROMPT, O-NEW | OP |
| Generic effort table | `xhigh`: "Long-running agentic and coding tasks (over 30 minutes) with token budgets in the millions". `low`: "simpler tasks… such as subagents" | All models | EFFORT | OP |
| Effort and reply length | "Effort has little effect on the length of assistant turn responses" | Fable 5.2 | F-PROMPT | OP |
| Per-message effort | Both models support changing effort mid-conversation (beta) without losing the cache. Changing top-level effort invalidates the cache | | EFFORT | OP |
| Prompt add-on costs (Fable 5.2) | "Finish the whole task" text: about half as many unfinished sessions at `medium`, +~30% output tokens. "You are the owner" line: +70–80% output tokens. Opening/recap line: +~20% | | F-PROMPT | OP |

## Q4. Claude Code and Max plan

| Claim | Figure / quote | Conditions | Source | Conf. |
|---|---|---|---|---|
| Default model | Pro, Max, Ultra, Team, Enterprise and the API "default to Opus 5.5". "No Fable model is the account-type default on any plan or provider" | Claude Code | CC-MODEL | OP |
| Claude Code default effort | "Fable 5.2, Opus 5.5, Sonnet 5.5, and Haiku 5.5 default to `medium`" | **Differs from the API, where Fable 5.2 defaults to `high`** | CC-MODEL; F-ANN says "Medium is the default in Claude apps and Claude Code" | OP |
| Effort levels in Claude Code | Both models: low, medium, high, xhigh, max | | CC-MODEL | OP |
| Selecting Fable | `/model fable` or `claude --model fable`. Fable 5.2 needs v2.1.321+. `fable` resolves to Fable 5.2 except in Claude apps gateway sessions | | CC-MODEL | OP |
| Effort precedence | 1) `CLAUDE_CODE_EFFORT_LEVEL`. 2) Level picked in-session with `/effort` or `/model`. 3) `--effort` at launch. 4) `modelSettings` per model or `effortLevel`. 5) The model's default | | CC-MODEL | OP |
| max persistence | "Unless you set it through the `CLAUDE_CODE_EFFORT_LEVEL` environment variable, Claude Code applies `max` to the current session only". `max` isn't accepted in `effortLevel`/`modelSettings` | | CC-MODEL | OP |
| Top-level `effortLevel` ignored | "Claude Code ignores a top-level `effortLevel` key for Opus 5.5, Sonnet 5.5, Haiku 5.5, Fable 5.2, and newer models" in user settings | Routers should use `--effort`, the env var or `modelSettings` | CC-MODEL | OP |
| Fable on Max | "You can use up to 50% of your weekly usage limits on Fable models at no extra cost. They draw from your plan's regular weekly usage limits and use them faster than other Claude models." This is not added on top of the weekly limit | Max, Ultra, premium Team/Enterprise seats | HC-FABLE | OP |
| Max limit structure | Max has a five-hour limit, a "weekly usage limit that applies across all models, and a separate weekly limit for Fable". Max gives 5x Pro every 5 hours and every week | Matches the three bars you see | HC-MAX, HC-CC | OP |
| Pricing-page wording | Max: "Fable included, up to half your weekly limit" | | PRICING | OP |
| **Fable vs Opus usage weight** | **Not stated anywhere.** The only wording is "use them faster than other Claude models" | | HC-FABLE, HC-MAX, PRICING, CC-COSTS | OP (absence) |
| After the Fable cap | Keep going on usage credits, or switch model | | HC-FABLE | OP |
| Pro | Fable is not in plan limits and is paid with usage credits | | HC-FABLE, PRICING | OP |
| Effort affects plan usage | Higher effort uses more tokens; pick a lower effort for routine tasks | | support.claude.com "How do usage and length limits work?" (seen in search snippet only) | OS |
| Launch resets | Max gets 1 to 3 Fable limit resets depending on subscription length. They expire 2027-03-08. A reset restores weekly Fable usage and refills the 5-hour window | | HC-OFFER | OP |
| Opus 5.5 launch limit change | "Five-hour usage limits are now higher on Pro, Max, Team, and seat-based Enterprise plans" | Size of the increase not stated | O-CL, O-ANN | OP |
| Rate limits (API) | "Claude Fable 5.2's rate limit is separate from Claude Opus 5.5's, with lower token limits at each tier" | API, not subscription | F-MIG | OP |

## Q5. Speed and fast mode

| Claim | Figure | Conditions | Source | Conf. |
|---|---|---|---|---|
| Opus 5.5 output speed | "more than 30 percent faster than Claude Opus 5" output tokens, and fewer tokens per task | | O-PROMPT, O-ANN | OP |
| Fable 5.2 output speed | "up to 30% faster than Claude Fable 5.1" | Per testers | F-ANN | OP |
| Tokens/sec or TTFT | **not found** for either model. The models overview gives qualitative latency only: both "Moderate" | | F-OV | OP |
| Fast mode speed | Up to 2.5x | Both models | CC-FAST, F-ANN, O-ANN | OP |
| Fast mode price | Opus 5.5 $8/$40; Fable 5.2 $16/$80 per MTok (2x standard). Flat across 1M context | | CC-FAST, F-MIG | OP |
| Fast mode on Max | "available via usage credits only and not included in the subscription rate limits"; "draws directly from usage credits, even if you have remaining usage on your plan" | Claude Code subscriptions | CC-FAST | OP |
| Fast mode switching cost | Turning it on mid-conversation re-bills the whole context at the uncached fast price. Fast and standard modes keep separate caches | | CC-FAST | OP |
| Fable fast-mode quirk | Fast mode on Fable 5.2 persists only if you turned it on while using Fable 5.2 | | CC-FAST | OP |
| Opus 5.5 time-budget signals | At `medium` with time-awareness prompts on DRACO: 47% less time and 60% less cost, −4.1 points | | COST | OP |

## Q6. Competitor numbers from their own vendors

| Model | Benchmark | Figure | Conditions | Source | Conf. |
|---|---|---|---|---|---|
| GPT-6.2 Astra / Sol | Release | 2026-11-17 | | OAI-SC | OP |
| GPT-6.2 Astra | Price | $8 in / $0.40 cached / $40 out | | OAI | OP |
| GPT-6.2 Sol | Price | $2 / $0.10 / $10 | | OAI | OP |
| GPT-6.2 Astra / Sol | GPQA Diamond (no tools) | 97.0% / 96.0% | Effort not stated | OAI-SC | OP |
| GPT-6.2 Sol | FrontierCode 2.0 | "within 0.5 pts" of Astra at ~1/5 the cost | Both at max. Absolute values were in charts and not extractable | OAI | OP |
| GPT-6.2 Astra | Terminal-Bench-Science 0.1 | +9 points over GPT-6 Astra (64.6% per O-CARD), so about 73.6%. **The arithmetic is mine**; OpenAI gives no absolute number in text | | OAI | U (derived) |
| GPT-6.2 Sol | Terminal-Bench 4.1 | 61.5% | Public leaderboard, cheating-adjusted. Max/best reasoning | G-CARD, G-EVAL | OS |
| GPT-6.2 Sol | FrontierCode 2.0 | 43.8% | Public leaderboard | G-CARD | OS |
| GPT-6.2 Sol | Terminal-Bench-Science 0.1 | 68.0% | | G-CARD | OS |
| GPT-6.2 Sol | AutomationBench | 41.3% | | G-CARD | OS |
| GPT-6.2 | SWE-bench Pro/Verified, Terminal-Bench 4.0, OSWorld, ARC-AGI | not found in OAI text or OAI-SC | Charts on OAI did not render as text | — | — |
| Gemini 4 Neon | Release / price | 2026-11-18. $3 in / $0.15 cached / $15 out. 1M context. Four thinking levels; default high, top xhigh | | G-BLOG | OP |
| Gemini 4 Neon | Terminal-Bench 4.1 | 65.2% (Opus 5.5: 65.8%) | Neon via Artificial Analysis with Antigravity CLI; others from the public leaderboard | G-CARD, G-EVAL | OP |
| Gemini 4 Neon | FrontierCode 2.0 | 46.2% at high (Opus 5.5: 47.3%) | Public leaderboard. **The Opus 5.5 figure differs from Anthropic's 45.5%** | G-CARD, G-BLOG | OP |
| Gemini 4 Neon | CursorBench 4.1 | 65.4% (Opus 5.5: 58.1%) | Version 4.1, not the 4.0 in Anthropic's cards | G-CARD | OP |
| Gemini 4 Neon | AutomationBench | 56.3% (Opus 5.5: 42.5%) | | G-CARD | OP |
| Gemini 4 Neon | Terminal-Bench-Science 0.1 | 70.5% (Opus 5.5: 63.3% vs Anthropic's 58.7%) | Self-computed with mini-swe-agent | G-CARD, G-EVAL | OP |
| Gemini 4 Neon | SWE-sweep | 39.0% in its own harness vs Opus 5.5 at 10.1% in Claude Code. Mini-SWE harness: 12.8% vs 3.6% | Self-computed by Google | G-CARD | OP (vendor-run) |
| Gemini 4 Neon | SWE-bench, OSWorld, ARC-AGI, GPQA | not found | | — | — |
| GPT-6 Astra (older) | Terminal-Bench 4.0 | 57.9% at high | As cited in Anthropic cards | O-CARD | OS |

## Q7. Behavioural differences that matter for routing

| Claim | Detail | Source | Conf. |
|---|---|---|---|
| Fable stops early at low effort | "On long, multistep tasks, Claude Fable 5.2 sometimes ends a turn before the work is done… This happens more often at `low` and `medium` effort" | F-PROMPT | OP |
| Fable is quiet during long turns | Writes "little user-facing text during long runs of tool calls". Progress notes arrive as `thinking` blocks, which are empty at the default display. Anthropic recommends Fable for async work "where nobody needs frequent updates" | F-PROMPT | OP |
| Fable follows cautions literally | Piled-up cautions in memory and notes, and "never" rules, lead to needless approval requests. Most visible in multi-agent setups | F-PROMPT | OP |
| Fable scope creep with ownership | The "you own the code" prompt leads to consolidation in about 75% of runs, plus unrequested tests and docs. A scope-limiting rule doesn't cancel it | F-PROMPT | OP |
| Fable max timeouts | 22 of 660 FrontierCode attempts timed out at max; none at lower levels | F-CARD 8.4 | OP |
| Opus 5.5 stops early in unattended runs | Text-only `end_turn` progress reports end unattended agent loops. Anthropic suggests a harness nudge, capped at 2 or 3 automatic continuations | O-PROMPT | OP |
| Refusals on coding (both) | Classifiers for `cyber`, `cryptanalysis`, `bio`, `frontier_llm`, `reasoning_extraction`. "Finding vulnerabilities in source code is allowed" on Opus 5.5. Flagged cyber requests fall back to Opus 4.8, bio to Opus 5. A prompt asking the model to "write out its reasoning" can trigger `reasoning_extraction` | O-PROMPT, F-PROMPT, F-ANN, O-ANN | OP |
| Fable 5.2 refusal rate | About 55% fewer blocks than Fable 5.1 (≈60% fewer cyber, ≈40% fewer bio) across claude.ai, Claude Code and Cowork | F-ANN | OP |
| Safeguard hit rate in coding evals | Terminal-Bench 4.0: 2.5% of requests flagged, affecting 10% of trials, for both Opus 5.5 and Fable 5.2 | O-CARD, F-CARD | OP |
| Model-switch cost | Opus 5.5 can't read Fable 5.2 thinking blocks, so after a switch from Fable to Opus the first turn has "higher cost and latency". Fable 5.2 can read Opus 5.5 blocks on the API | F-MIG, O-NEW | OP |
| Fable low vs Opus high | SWE-bench Pro: Fable `low` 94.6% at $0.39 per solved task vs Opus `high` 95.5% at $0.30. Defect search: Fable from low to high is 1.6 to 5.9 points above Opus `high`, at 1.5 to 2.4 times the cost | COST | OP |

---

## What this implies for routing (interpretation, not fact)

**Opus 5.5**
- **medium.** This should be the default lane. Anthropic's own data puts it at or above Opus 5 at high. Its SWE-bench Pro subset cost is about 40% under `high` for −2.5 points. It is the best FrontierCode v1.1 setting (54.6%), and it is Anthropic's recommended starting point.
- **low.** Fine for subagents, quick edits and checkable tasks. It scores 87.4% on the SWE-bench Pro subset at about half the cost of medium, but loses badly on research and defect search (−13 to −34 points). Anthropic's "low, then re-run failures at high" pattern fits a router well.
- **high.** The step up for hard coding: +2.5 points over medium at about 1.4x the cost. CursorBench is 56.0% at both high and xhigh.
- **xhigh.** Use only where measured. On the SWE-bench Pro subset it costs 2.5x `high` per task for about +1 point. On Terminal-Bench 4.0 it was Anthropic's chosen setting, roughly equal to max.
- **max.** Not worth a routing lane. It doesn't beat xhigh on Terminal-Bench, and Claude Code won't persist it without the env var.

**Fable 5.2**
- **Usage cost on Max.** On a subscription, the binding cost is the Fable weekly bar plus an unquantified "faster" draw. Use Fable where Opus at high has measurably failed, or for long unattended runs.
- **low.** This is the surprising lane. It reaches 94.6% on SWE-bench Pro (close to Opus `high`) at about 1.3x Opus-high cost per solved task, and Anthropic says it beats Fable 5.1 at higher effort. But it is the most likely level to stop early on long tasks, so pair it with a "finish the task" instruction or keep it to well-specified work.
- **medium.** This is the Claude Code default, but Anthropic's data shows little gain over `low` (DRB II 55.0 vs 54.5; FrontierCode 37.6 vs 34.2) for more spend.
- **high.** The documented sweet spot. It roughly ties Opus 5.5 at max on FrontierCode 2.0 and CursorBench at about half the cost. Note that a router relying on Claude Code's default gets `medium`, not the API's `high`. Pass `--effort high` explicitly.
- **xhigh.** Worth keeping only for the hardest long coding tasks. It is the best FrontierCode 2.0 score (49.1%) at 2.1x the cost of high. On CursorBench it was flat (56.3 vs 56.9), and it triggers self-review subagents that multiply spend.
- **max.** Ceiling measurement only. FrontierCode fell (45.7%, with timeouts) at 6.6x high's cost, ARC-AGI-3 was lower than at high, and CursorBench used 3.6x the tokens of high for +3.1 points.

**Comparisons**
- Vendors' own cross-model numbers disagree. For example, Google lists Opus 5.5 at 47.3% on FrontierCode 2.0 where Anthropic lists 45.5%, and the benchmark versions differ (Terminal-Bench 4.0 vs 4.1, CursorBench 4.0 vs 4.1).
- Treat cross-vendor rows as rough positioning only.

---

## Not found (and what was tried)

- **Fable vs Opus usage-weight multiplier on Max** (for example "Fable counts N× Opus"): not stated. Checked HC-FABLE, HC-MAX, HC-CC, HC-OFFER, PRICING, CC-MODEL, CC-COSTS, O-CL and the usage-limit best-practices article. The only wording found is "use them faster than other Claude models".
- **Size of the Opus 5.5 five-hour limit increase**: not quantified (O-ANN, O-CL).
- **Absolute weekly or 5-hour limits** (tokens, messages or hours) for Max: not published. The only figure is "5x Pro".
- **Tokens/second, TTFT or latency figures** for either model: not found. There are relative claims only (+30%, fast mode 2.5x) and the "Moderate" latency label.
- **SWE-bench Verified**: not reported for either model (the Opus 5.5 card dropped it).
- **GPQA**: not reported for either Anthropic model.
- **ARC-AGI for Opus 5.5**: not found in O-CARD or O-ANN.
- **Opus 5.5 per-effort numbers for low/medium/high on Terminal-Bench**: not given in text. Chart values on O-ANN were not extractable.
- **Fable 5.2 SWE-bench Pro at effort levels other than low and high**: not given.
- **GPT-6.2 Astra/Sol SWE-bench Pro, Terminal-Bench 4.x and OSWorld from OpenAI itself**: not in extractable text. Tried OAI (charts render as placeholders) and OAI-SC (first 200k characters).
- **Gemini 4 Neon SWE-bench, OSWorld and ARC-AGI**: not on G-CARD or G-BLOG.
- **Neon tokens/sec and per-level effort scaling numbers**: not given.
- **support.claude.com "How do usage and length limits work?"** (effort effect on usage): seen only in a search snippet, not fetched directly.
