# Gemini 4 Neon, Argon and Hydrogen: public evidence for routing

Researched 2026-12-09. All pages were read on 2026-12-09 unless another date is given. Evidence grades used throughout:
- **[OFF]**: official Google page (vendor claim)
- **[IND]**: independent measurement
- **[OPN]**: opinion or sentiment

## 0. Corrections to the premise (read first)

1. **There are four Gemini 4 models, not three.** The family is Argon, Carbon, Neon and Hydrogen. **Carbon** (`gemini-4-carbon`, GA 2026-11-10) is Google's flagship: "our strongest frontier model" [OFF, Google AI on X; blog.google "Gemini 4 Carbon: our next frontier model"]. **Neon** sits in the middle: "between Gemini 4 Hydrogen and Gemini 4 Carbon" [OFF, model card]. **Hydrogen** is the fast, cheap everyday model. **Argon** was the first Gemini 4 flagship (announced 2026-09-30) and has now been superseded.
2. **Argon is being retired.**
   - API: "Gemini 4 Argon (`gemini-4-argon`) is deprecated. Effective December 15, 2026…" After that date, API calls route automatically to Carbon at Carbon rates [OFF, aistudio.google.com/docs/models/gemini-4-argon].
   - Antigravity: the official model page shows Argon **only for Gemini Enterprise**. It is not available on Free, Plus, Pro or Ultra [OFF, antigravity.google/docs/models]. Third-party trackers date its removal from personal Pro/Ultra pickers to 2026-11-30. On a Google AI Pro or Ultra subscription, **Argon is probably not selectable in Antigravity today**. Check `/model` to confirm.
   - In the Gemini app, Neon replaced Argon in the model picker from 2026-11-18 [OFF via Google support forum; 9to5google].
3. **Thinking-level names differ between surfaces.** The API uses `low / medium / high / xhigh`. The Antigravity selector shows `Low / Medium / High / Extra`, and "Extra" maps to `xhigh` in the CLI [OFF]. Defaults also differ: in the API, Neon and Hydrogen default to `high`; in Antigravity, every Gemini model defaults to **Medium** [OFF, both pages].
4. **Antigravity has an "Orchestrator" mode.** It is a planner + executor pair. On Pro/Ultra the planner can be Neon (the default), Carbon or Claude Opus 5.5, and the executor can be Hydrogen (the default), Neon or Claude Sonnet 5.5. `--effort` does not apply to it [OFF, antigravity.google/docs/models].

## 1. Facts per model

| | **Gemini 4 Neon** | **Gemini 4 Argon** | **Gemini 4 Hydrogen** | (Carbon, for reference) |
|---|---|---|---|---|
| Model ID | `gemini-4-neon` | `gemini-4-argon` (deprecated) | `gemini-4-hydrogen` | `gemini-4-carbon` |
| Release | 2026-11-18 [OFF model card] | Announced 2026-09-30 (Fairwind cyber cohort first); GA 2026-10-13 [TechCrunch; Wikipedia] | 2026-11-12 [OFF Antigravity blog] | Fairwind 2026-10-28, GA 2026-11-10 |
| Google's positioning | "frontier-level intelligence with fast end-to-end task completion"; "balances depth and efficiency"; aimed at complex SWE, knowledge work and science; "adapted from Gemini 4 Carbon" [OFF] | "deprecated Gemini 4 frontier reasoning model" [OFF]. At launch: "frontier performance in complex workflows across real-world software engineering, knowledge work, and cybersecurity defense" [OFF, Google on X] | "speed and efficiency for everyday coding and agentic workflows"; parallel sub-agents; default model of the Antigravity managed agent; "adapted from Carbon" [OFF] | "most capable reasoning model"; for the hardest long-horizon work |
| Context | 1,048,576 tokens unified in the API; 64K synchronous output, up to 1M with long decode [OFF]. **Antigravity caps Neon at "up to 512K"** [OFF Antigravity docs] | 1,048,576; 65,536 sync output, up to 1M long decode [OFF] | 1,048,576; 65,536 sync output [OFF] | 1,048,576 |
| API price, standard ($/M in / out) | $3 / $15; cache $0.15; batch/flex $1.50 / $7.50 [OFF]. Not on the free tier | $4 / $20 since 2026-12-01 (was $2 / $10) [OFF] | $1.50 / $7.50; cache $0.075 [OFF]. Has a free tier | $4 / $20 since 2026-12-01 (was $2 / $10) |
| Thinking levels (API) | low, medium, **high (default)**, xhigh; `minimal` rejected [OFF] | low, medium, high (default not stated on the model page; third-party guides and the Neon docs say medium) | low, medium, **high (default)**, xhigh; `minimal` rejected [OFF API doc]. The Antigravity launch blog says medium is the default: an official-source inconsistency | low, **medium (default)**, high |
| Thinking levels (Antigravity selector) | Low, **Medium (default)**, High, Extra | Low, Medium (default), High (Enterprise only) | Low, **Medium (default)**, High, Extra | Low, Medium (default), High |
| Modalities | Input: text, image, audio, video; output: text [OFF model card] | Input: text, image, video, audio, docs; output: text [OFF] | Text, images, audio, video in [OFF] | Text, image, audio, video in; text out |
| Speed claims | "leaner token usage", "fewer steps" [OFF]; no numbers. AA measures ~97–107 tok/s by level [IND] | none found | "speed and efficiency"; >5x fewer fabricated claims than 3.8 Flash [OFF]. AA measures ~169–184 tok/s [IND] | AA ~59 tok/s at high (cited by VentureBeat) |
| Antigravity plans | Pro (paid), Ultra, Enterprise; **default model** for new conversations on eligible plans [OFF] | Enterprise only [OFF] | All plans incl. Free/Plus; default on Free, Plus and Pro trials [OFF] | Pro (paid), Ultra, Enterprise |
| Knowledge cutoff | March 2026 [OFF model card] | not stated | not found | not checked |

**Antigravity usage weights:** none are published. All Gemini models share one Gemini "Weekly Limit" and one "Five Hour Limit". Claude models use a separate pool [OFF]. Google publishes no per-model multipliers. A third-party claim that Carbon burns 4x Neon's quota and 8x Hydrogen's is not confirmed officially. An independent measured run (ai-muninn, 2026-11-23) used these five-hour quota points per task [IND]:
- Hydrogen high: ~1.2–1.65
- Hydrogen xhigh: ~1.8–2.2
- Neon high: ~2.5–3.7
- Orchestrator (Neon xhigh planner + Hydrogen xhigh executor): ~4.0–4.2
- Neon xhigh: ~5.6–6.4
- /swarm: ~7.5–7.9

Gemini app tiers: Free gets Hydrogen, AI Pro adds Neon, only Ultra gets Carbon in the app (Antigravity is different: Carbon is on paid Pro there).

## 2. Benchmarks

### 2a. Artificial Analysis Intelligence Index (artificialanalysis.ai leaderboard and model pages, read 2026-12-09) [IND]

| Model (effort) | Intelligence Index | Cost / index task | Time / task | First answer token |
|---|---|---|---|---|
| Claude Fable 5.2 (max) | 65 | $26.54 | 41.1 min | 228.7 s |
| GPT-6.2 Astra (max) | 62 | $4.00 | 17.6 min | 207.3 s |
| Claude Fable 5.2 (xhigh / high) | 62 / 62 | — | — | — |
| **Gemini 4 Neon (xhigh)** | **62** (61 at launch) | $6.44 | 24.3 min | 56.6 s |
| Gemini 4 Carbon (high) | 60 | $7.76 | 30.0 min | 70.8 s |
| **Gemini 4 Neon (high)** | **60** | n/s | 14.5 min | 29.3 s |
| Claude Opus 5.5 (max) | 59 | $10.04 | 24.5 min | 319.4 s |
| GPT-6.2 Sol (max) | 57 | $1.01 | 10.9 min | 115.4 s |
| **Gemini 4 Neon (medium)** | **55** | n/s | 7.8 min | 23.7 s |
| Claude Sonnet 5.5 (max) | 55 | $10.02 | 33.8 min | 251.5 s |
| **Gemini 4 Hydrogen (xhigh)** | **54** | $3.16 | 14.0 min | 43.3 s |
| **Gemini 4 Hydrogen (high)** | **51** | n/s | 8.1 min | 17.9 s |
| **Gemini 4 Argon (high)** | **51** (50 at launch) | $7.06 | 32.2 min | 45.9 s |
| **Gemini 4 Neon (low)** | **44** | n/s | 3.5 min | 14.8 s |
| **Gemini 4 Hydrogen (medium)** | **41** | n/s | 3.8 min | 11.9 s |
| **Gemini 4 Hydrogen (low)** | **27** | n/s | 1.4 min | 6.0 s |

Output tokens per index task: Neon 142k (xhigh), 90k (high), 50k (medium), 22k (low). Hydrogen 154k (xhigh), 85k (high), 39k (medium), 14k (low). "n/s" means not shown.

### 2b. Artificial Analysis Coding Agent Index v2.1 (artificialanalysis.ai/agents/coding-agents, read 2026-12-09) [IND]

The index is the mean of FrontierCode-AA 2.0, Terminal-Bench 4.1 and SWE-Atlas-QnA-AA, run in each vendor's own harness. Two kinds of numbers appear below:
- **Confirmed in page text:** Neon's 59, $6.86 and 30.5 min (antigravity-cli page). Opus 5.5 at 58 / $12.61 and Fable 5.2 at 58 / $15.47 are also corroborated by MindStudio.
- **Read from chart order:** all other values. The bars and labels are listed in sorted order, so each value was matched to the label in the same position. Treat these as close but unverified.

| Harness – model (effort) | Coding Agent Index | Cost / task | Agent wall time / task |
|---|---|---|---|
| **Antigravity CLI – Neon (xhigh)** | **59** | $6.86 | 30.5 min |
| Claude Code – Fable 5.2 (xhigh) | 58 | $15.47 | 53.3 min |
| Claude Code – Opus 5.5 (max) | 58 | $12.61 | ~1.1 h |
| Claude Code – Sonnet 5.5 (max) | 56 | $11.40 | ~1.4 h |
| Codex – GPT-6.2 Astra (max) | 53 | $5.12 | 25.1 min |
| **Antigravity CLI – Hydrogen (xhigh)** | **52** | $4.45 | 32.1 min |
| Codex – GPT-6.2 Sol (xhigh) | 50 | $0.90 | 12.6 min |

Argon and Carbon are not on this board. AA's own wording on the Antigravity CLI: "amongst the leading coding agents", "somewhat expensive", "notably fast". Per-component scores (from model pages): Neon xhigh scores Terminal-Bench 4.1 65.2% and FrontierCode-AA 2.0 44.4%; Hydrogen xhigh scores TB 4.1 55.1% and FC-AA 39.0%.

### 2c. Terminal-Bench 4.1 (tbench.ai leaderboard, read 2026-12-09) [IND]

| Rank | Harness – model | Accuracy |
|---|---|---|
| 2 | Claude Code – Opus 5.5 (max) | 65.8% ± 3.1 |
| 2 | Claude Code – Fable 5.2 (max) | 65.8% ± 2.8 |
| 4 | Antigravity CLI – Carbon (high) | 64.5% ± 3.2 |
| 6 | Codex – GPT-6.2 Astra (max) | 62.1% ± 2.3 |
| 7 | Codex – GPT-6.2 Sol (max) | 61.5% ± 2.8 |
| 8 | **Antigravity CLI – Neon (xhigh)** | **61.2% ± 2.8** |
| 13 | **Antigravity CLI – Hydrogen (high)** | **56.4% ± 3.0** |
| 14 | **Antigravity CLI – Argon (high)** | **55.5% ± 2.8** |

Google's own claims are higher: Neon 65.2% (model card, "cheating-adjusted") and Hydrogen 57% [OFF].

### 2d. Vendor benchmark table, Neon model card (2026-11-18) [OFF]

| Benchmark | Neon | Opus 5.5 | GPT-6.2 Sol |
|---|---|---|---|
| CursorBench 4.1 | 65.4% | 58.1% | — |
| FrontierCode 2.0 | 46.2% | 47.3% | 43.8% |
| AutomationBench | 56.3% | 42.5% | 41.3% |
| GraphWalks 256k–1M BFS | 95.2% | 66.8% | 80.1% |
| SWE-sweep, provider harness / Mini-SWE harness | 39.0% / 12.8% | 10.1% / 3.6% | 8.3% / 11.6% |

The SWE-sweep gap shrinks sharply on the neutral harness.

### 2e. SWE-bench Pro

- **Scale's standardized board (labs.scale.com):** results found only for Argon. Third-party copies give it 92.16 (high, mini-swe-agent) or 99.2, depending on view. No Neon or Hydrogen entry was found, and Scale's board has no Opus 5.5 entry.
- **Vendor-reported:** Opus 5.5 89.9% and Fable 5.2 93.0% (llm-stats).
- No Gemini Neon or Hydrogen SWE-bench Pro number was found. Searches tried: "SWE-bench Pro leaderboard Gemini 4 Neon Hydrogen", plus the Scale and llm-stats pages via results.

### 2f. Arena (formerly LMArena) [IND, human preference]

| Board (page date) | Opus 5.5 | Fable 5.2 | GPT-6.2 Astra | GPT-6.2 Sol | **Neon** | **Argon** | **Hydrogen** | Carbon |
|---|---|---|---|---|---|---|---|---|
| WebDev (2026-12-06) | 1,817 (#2, max) | 1,817 (#1, xhigh) | 1,769 (#4) | 1,753 (#8) | **1,759 (#6, xhigh)** | — | **1,700 (rank not shown)** | 1,758 (#7) |
| Text (2026-11-22) | 1,507 (#5, high) | 1,502 (#8, max) | unranked on page | unranked | **1,512 (#3, xhigh)** | **1,520 (#2, high)** | not in top 15 | 1,527 (#1) |
| Creative Writing (2026-11-22) | 1,518 (#3) | 1,525 (#1) | — | — | **1,504 (#5)** | **1,521 (#2)** | **1,492 (#8, xhigh)** | 1,518 (#4) |

Arena lists Neon xhigh on the WebDev Pareto frontier (score per dollar): $2.44 against Opus 5.5 $8.93 and Fable 5.2 $11.97.

### 2g. Design Arena / Intelligence.ai (DesignArena HTML overall, updated 2026-12-09) [IND, human preference]

| Rank | Model | Elo | Win rate |
|---|---|---|---|
| 2 | Claude Fable 5.2 | 1460 | 64.7% |
| 3 | GPT-6.2 Sol | 1459 | 65.6% |
| 6 | Claude Opus 5.5 | 1440 | 60.8% |
| 7 | GPT-6.2 Astra | 1440 | 61.6% |
| 9 | **Gemini 4 Neon** | **1433** | 61.8% |
| 10 | Gemini 4 Carbon | 1431 | 62.2% |
| 13 | Claude Sonnet 5.5 | 1415 | 57.5% |

Other Design Arena boards (designarena.ai and search excerpts, early Dec):
- 3D Design: Neon 1487 (top Gemini; DesignArena says "3rd" overall), Carbon 1471, Hydrogen 1401.
- Website: Neon 1339, Hydrogen 1320.
- Frontend overall: Hydrogen 1387.
- Contra Labs Frontier Design: Neon #13 (1447), Hydrogen #20 (1303). Rows for the Claude models were not captured.

### 2h. Writing benchmarks: EQ-Bench (eqbench.com, read 2026-12-09) [IND, LLM-judged]

- **Creative Writing v3 (Elo):**
  - GPT-6 Astra 2174.8 (#1); Claude Opus 5.5 2054.9.
  - Carbon 1799.2, slop score 3.1.
  - **Argon 1755.1, slop 3.2** (about 35th of 150).
  - For comparison, Opus 5.5's slop is 1.4 and GPT-6 Astra's is 1.2.
  - **Neon, Hydrogen, Fable 5.2 and the GPT-6.2 models are not listed.**
- **Longform Writing:**
  - Claude Opus 5 86.3 (#1); **Opus 5.5 84.6 (#3), slop 9.0**.
  - GPT-6 Astra 82.8; GPT-6 Sol 82.8.
  - Carbon 81.2 (#14).
  - **Argon 80.9 (#15), slop 16.7**.
  - Neon, Hydrogen, Fable 5.2 and GPT-6.2 are not listed.

### 2i. LiveBench 2.0 (livebench.ai, cached 2026-12-09) [IND]

| Model | Overall | Agentic | Design | Coding | Reasoning | $/successful task |
|---|---|---|---|---|---|---|
| **Gemini 4 Neon** | **87.4 (#1)** | 82.6 | 81.5 | 89.7 | 89.6 | $2.654 |
| Claude Fable 5.2 (xhigh) | 84.9 | 82.9 | 85.1 | 79.2 | 88.8 | $9.850 |
| GPT-6.2 Astra | 84.9 | 70.8 | 82.8 | 91.9 | 91.6 | $1.941 |
| Claude Opus 5.5 | 83.4 | 72.8 | 83.3 | 87.1 | 92.2 | $6.723 |
| Gemini 4 Carbon | 83.3 | 71.8 | 80.2 | 91.0 | 90.6 | $4.057 |
| GPT-6.2 Sol | 80.3 | 63.6 | 80.0 | 83.7 | 90.6 | $0.523 |
| **Gemini 4 Argon** | **77.7** | 58.5 | 69.2 | 85.7 | 95.1 | $3.323 |
| **Gemini 4 Hydrogen** | **77.0** | 61.8 | 77.3 | 78.5 | 88.6 | $1.924 |

Note that LiveBench's "Design" column puts Neon (81.5) below Fable 5.2, Opus 5.5 and Astra.

### 2j. Vals Index (vals.ai, updated 2026-12-08) [IND]

| Rank | Model | Score | Cost / test | Duration / test |
|---|---|---|---|---|
| 1 | Claude Fable 5.2 | 70.06% | $17.94 | 43m42s |
| 3 | **Gemini 4 Neon** | **69.23%** | $7.40 | 31m25s |
| 5 | Claude Opus 5.5 | 68.70% | $24.77 | 1h25m |
| 6 | **Gemini 4 Argon** | **67.37%** | $10.58 | 44m58s |
| 7 | **Gemini 4 Hydrogen** | **67.07%** | $7.75 | 32m05s |
| 8 | GPT-6.2 Astra | 66.36% | $10.68 | 52m16s |
| 9 | GPT-6.2 Sol | 65.07% | $3.18 | 41m47s |

Google's launch figure for Neon (70.9%) was vendor-supplied and is higher than the current public number.

### 2k. Other boards

- **AI Coding Daily** (aicodingdaily.com/leaderboard, 2026-12-09) [IND]. Six projects, total out of 100; edge-case testing out of 20, bug finding out of 10. Gemini rows were run in Antigravity.

  | Model (effort) | Rank | Total | Edge-case | Bug finding | $ / prompt | Time / prompt |
  |---|---|---|---|---|---|---|
  | Fable 5.2 (medium) | 1 | 92.46 | 19.75 | 9.52 | | |
  | Astra (high) | 2 | 91.74 | 20 | 8.15 | | |
  | Sol (high) | 4 | 90.74 | 19 | 8.92 | $0.29 | |
  | Opus 5.5 (high) | 7 | 87.93 | 19 | 8.37 | $0.82 | 3:06 |
  | Opus 5.5 (medium) | 8 | 87.44 | 18.5 | 8.4 | | |
  | **Neon (xhigh)** | 9 | **87.22** | 18.75 | **9.92** | $1.72 | 11:28 |
  | **Hydrogen (xhigh)** | 12 | **86.55** | 17.75 | 9.03 | $0.87 | 6:18 |
  | **Neon (high)** | 13 | 85.30 | 18.75 | 9.27 | | |
  | **Hydrogen (high)** | 15 | **84.82** | 18.75 | 7.92 | $0.45 | 3:41 |
  | **Neon (medium)** | 16 | 84.12 | 17.5 | 8.02 | | |
  | Opus 5.5 (low) | 28 | 80.02 | 17.75 | 6.28 | | |
  | **Hydrogen (medium)** | 34 | **78.20** | 17 | 6.18 | $0.22 | 1:46 |

- **ARC Prize (ARC-AGI-3)** [IND, via third-party copies]: Fable 5.2 81.17%, GPT-6.2 Astra 70.31%, Carbon 65.1%. **No Neon, Hydrogen or Opus 5.5 score found.** The official arcprize.org page did not appear in searches.
- **OpenRouter** [IND, usage]:
  - OpenRouter's "State of AI 2026" report: Neon was the top coding-spend model in the week of 2026-11-23, with 17%.
  - Week to 2026-12-07 (i10x): Neon is #2 in Implementation spend at 11.9%, behind Opus 5.5 at 20.1%.
  - OpenRouter on X: 77% of Neon tokens since launch went to software tasks.
  - **No Hydrogen or Argon usage data found.**
- **FrontierCode:**
  - [OFF] Neon 46.2% (high) vs Opus 47.3%.
  - [IND, AA's FrontierCode-AA 2.0] Neon xhigh 44.4%, Hydrogen xhigh 39.0%.

## 3. The owner's impressions

### Impression 1: Neon is good for design (UI/front-end, taste, architecture/planning) and sometimes a good orchestrator

**Verdict: partly supported.**
- Neon is the best Gemini for front-end/design and competitive on cost, but measured human-preference boards put it **below** Claude Fable 5.2, Opus 5.5 and the GPT-6.2 models.
- Sentiment on taste is split. Evidence for planning and review is positive.
- Neon as orchestrator is officially intended and widely used, but independent measurements show cost savings, not quality gains, over Neon alone.

**Design, measured [IND]:**
- Arena WebDev: Neon 1,759 (#6) vs Opus 5.5 / Fable 5.2 1,817 and Astra 1,769. Neon is on the Pareto frontier at $2.44 vs $8.93 for Opus.
- DesignArena HTML: Neon #9 (1433) vs Fable 5.2 1460, Sol 1459, Opus 5.5 1440.
- LiveBench Design: Neon 81.5 vs Fable 5.2 85.1, Opus 5.5 83.3.
- Neon's one clear design lead is **3D**: about 3rd on DesignArena 3D (1487).
- DesignArena published "Gemini 4 Neon Hasn't Kept Up with Evolving Design Taste" (~2026-12-06, x.com/Intelligence_ai/status/2129682372820169053). It says Neon's designs are "a translation along the same vector in design space" from 3.8 Flash and have not "completely cut out AI antipatterns".

**Design, opinion [OPN]:** about 5 voices are positive and about 3 negative or mixed.
- For: Johnnie Manzari, "Gemini 4 Neon is my favorite coding model for UI design… Opus 5.5 and Fable 5.2 require more steering" (x.com/johnnie/status/2123285488631246925).
- For: Owain Lewis preferred Neon's Typeform-style build and called Opus's "generic Claude slop" (newsletter.aiengineer.co, 2026-11-25). He also doubts one-shot demos are a fair test.
- For: cedric_chee, "design taste close to Opus 5.5".
- Against: Theo (via flaviocopes.com, 2026-11-23), Neon "broke fonts and visuals" in a 3D test.
- Mixed: MotionViz says Neon needs a "taste file" or design skill. Dara A. reports that Google's Frontend Design skill "improves Neon's designs by a good margin".

**Architecture, planning and review [OPN, positive, about 5 voices]:**
- Simon Sarris, quoted by Zvi in AI #196: "if you made a codebase with Opus, ask Neon to critique it."
- Owain Lewis runs Opus 5.5 to build and Neon to review: "I just like its code reviews."
- Theo: 21 valid code-review findings with zero wrong claims.
- AI Coding Daily [IND]: Neon xhigh has the **highest bug-finding score on the board** (9.92/10, vs Opus 5.5 high 8.37 and Fable 5.2 9.52).
- Against: on passive architecture Q&A, Neon made 10 wrong claims out of 72 (Theo).

**Orchestrator:**
- [OFF] Neon is the default Orchestrator planner in Antigravity, and the model card recommends it "as a sub-agent orchestrated alongside frontier models".
- [OFF] Google's Orchestrator numbers (measured with a Carbon planner): near-Carbon success on Terminal-Bench 4.1 with ~24% less quota and 19% faster.
- [IND] ai-muninn: across 3 matched pairs, Orchestrator (Neon xhigh + Hydrogen xhigh) used ~32% less quota and ~17% less time than Neon xhigh alone. Neon *high* alone was cheaper still. All configurations scored 100, so quality was not separated.
- [OPN] A Google forum user (James_A, 2026-11-22) has "not found orchestrator to be better than picking one model". In his logs, cache misses reread 50–100k tokens, Neon alone would cost "10% less to 2% more", and Hydrogen made "one or two obvious mistakes".
- [OPN] A forum report says Orchestrator rewrote whole Apps Script files instead of patching them. A Medium (Google Cloud) writer calls it "a very good default for daily work".
- No independent evidence was found of Neon orchestrating *non-Gemini* sub-agents.

### Impression 2: Argon is good for writing

**Verdict: partly supported, and now mostly moot.** Argon is retired from personal Antigravity plans and is deprecated in the API from 2026-12-15.

- **Human preference [IND]:** Arena Creative Writing has Argon at **#2 (1,521)**, between Fable 5.2 (1,525) and Opus 5.5 (1,518). Arena Text also has Argon at #2 (1,520).
- **LLM-judged [IND]:** EQ-Bench Creative Writing v3 has Argon at 1755 Elo vs Opus 5.5 at 2055, with a slop score of 3.2 vs 1.4. EQ-Bench Longform has Argon at 80.9 (#15) vs Opus 5.5 at 84.6 (#3), with slop 16.7 vs 9.0. These say Argon writes with noticeably more "LLM-isms" than Claude.
- **Stylometry [IND]:** Graphite "AI Tells" found Argon uses more mannered prose (metaphor, flourish, em dashes) than Opus 5.5 and Astra. Its word distribution is 17% further from human writing than Opus 5.5's. The study says this does not measure quality.
- **Practitioners [OPN]:** Every's panel (2026-10-13) is about 4 voices and splits.
  - Dan Shipper: "this thing is actually really good for writing in particular". He credits its structural editing.
  - Mike Taylor's voice-matching test: "a close second" to Opus; "Claude writing just spikier."
  - Katie Parrott: one-shot drafts have "complicated syntax, elevated vocabulary"; "Dan is wrong and Claude models are the best for writing". She does rate its editorial judgment highly.
  - Every's tip: "Don't use it for one-shot drafts. Talk the piece through and revise with it."
  - Every later said its author was "keeping Argon for writing" over Carbon.
  - QuantSlant's single run of a blind Polish creative-writing test: Argon 81.8 vs Opus 5.5 90.1.
- **Overall:** Argon is a strong structural editor and collaborator that people like in blind preference votes. It does not beat Opus 5.5 or Fable 5.2 on prose, and it is more slop-prone.
- **Neon or Hydrogen for writing:**
  - Arena Creative Writing: Neon #5 (1,504), Hydrogen #8 (1,492), both below Argon and Opus 5.5.
  - HN user relistan: "For planning documents about complex work, Hydrogen does a fantastic job of both the analysis and the writing."
  - Zvi (AI #196): "AIs remain remarkably bad at writing."

### Impression 3: Hydrogen is a powerful implementer, but less thorough than Opus 5.5

**Verdict: supported.** Both halves have independent measured evidence.

- **Strong and fast implementer [IND]:**
  - AA Coding Agent Index: Hydrogen xhigh 52, above GPT-6.2 Sol xhigh (50) and close to Astra max (53), at $4.45 per task.
  - AI Coding Daily: Hydrogen xhigh 86.55 vs Opus 5.5 high 87.93. Hydrogen high (84.82, $0.45, 3:41) is about level with Opus 5.5 medium (87.44) and far above Opus 5.5 low (80.02).
  - Terminal-Bench 4.1: 56.4% at high, vs 65.8% for Opus 5.5 max.
  - ai-muninn: Hydrogen high finished the same tasks at 100% in less than half of Neon high's time and quota.
  - Bito: 65% faster than Opus.
  - CursorBench 4.1 (vendor-reported via BenchLM): Hydrogen 61.4% vs Opus 58.1%.
- **Less thorough than Opus 5.5 [IND]:**
  - **Bito** (updated 2026-11-30; Hydrogen run in Claude Code at default high). Overall 77.6% vs Opus 5.5 86.9%. Hard 5-turn sessions 71.6% vs 84.1%. 20-turn session 77.0% vs 89.4%. One-shot questions are equal (87.4 vs 87.5).
  - Bito's account of where Hydrogen falls short: it makes "claims that sound right but aren't" (~0.8 misleading claims per answer vs ~0.3 for Opus); its "mistakes are the kind a reviewer has to catch". On the rate-limiting task, all four Hydrogen sessions misread Redis-drop behaviour, against one of four for Opus. Hydrogen lost most points on investigation, mid-session requirement changes, PR descriptions and runbooks.
  - AI Coding Daily edge-case testing: Hydrogen xhigh 17.75 and high 18.75, vs Opus 5.5 high 19 and Astra 20. Bug finding: Hydrogen high 7.92 vs Opus high 8.37. The gap is small.
  - BenchLM Bug Hunt Bench (via search excerpt; not verified on the page): Opus 41.7 fixes vs Hydrogen 32.7.
- **Practitioner opinion [OPN]:**
  - Google forum (James_A): Hydrogen "made one or two obvious mistakes that Neon plausibly would not have."
  - Every said the same of Argon, Hydrogen's predecessor in Google's line (Hydrogen was adapted from Carbon, not Argon), so this is only indirect: weaker than Claude at self-verification, and "In 17 of 38 benchmark runs, it opened and closed its code-review step just 30 milliseconds apart. So check its work."
  - ai-muninn: Antigravity can report "SUCCESS" after a denied command or a cancellation.
- **"Stops early":** no direct evidence found for Hydrogen. Bito says only that it "finishes long sessions in fewer, shorter steps".

## 4. Effort levels

| Model | Evidence | Reading |
|---|---|---|
| **Neon** | AA Intelligence: low 44, medium 55, high 60, xhigh 62. Time per task 3.5 / 7.8 / 14.5 / 24.3 min [IND]. AI Coding Daily: medium 84.12 ($0.60, 4:03), high 85.30 ($0.98, 7:26), xhigh 87.22 ($1.72, 11:28) [IND]. ai-muninn: high and xhigh both scored 100; xhigh took 1.4x the time and 1.9x the quota [IND]. cedric_chee's 3D build: quota xhigh 6.4%, high 4.8%, medium 4.4% [OPN]. | **High is the knee.** Medium to high gains +5 AA points; high to xhigh gains +2 for about 1.7x the time. Antigravity defaults to **Medium**, which is a notable step down (55 vs 60 on AA). |
| **Hydrogen** | AA: low 27, medium 41, high 51, xhigh 54. Time per task 1.4 / 3.8 / 8.1 / 14.0 min [IND]. AI Coding Daily: medium 78.20 → high 84.82 → xhigh 86.55 [IND]. Simon Willison: high used 5,311 output tokens (3.99¢), xhigh used 31,477 (23.61¢), giving a pelican "competitive with Neon" [OPN/IND]. ai-muninn: xhigh scored no better, at 1.7x time [IND]. | **High minimum.** Medium is a large drop (41 vs 51 on AA; 78 vs 85 on AICD). **The Antigravity default is Medium, so raise it.** xhigh adds little for coding and can cost about 6x the tokens. |
| **Argon** | Every: "Start at low effort. Moving to high took only 1.7x as long… vs. 18x on Opus 5.5" [OPN]. | Not actionable: Argon is being retired. |
| (Carbon) | Every, with a 10-minute cap: low 81, medium 62, high 54. Without the cap: 81 / 76 / 80 [OPN/IND, small n]. | Low effort is competitive when time is constrained. |

## 5. Reported weaknesses that matter for routing

- **Antigravity harness:**
  - Every's panel: "a terrible harness" (Shipper); "feels like we're coding back a year" (Kieran). No cloud, SSH or projects (as of 2026-10-13).
  - Theo: the adapter dropped `html_render` frames and Neon appeared to stop twice without output.
  - Third-party logs: Neon accounted for 20 of 27 Antigravity drop events, tied to resuming old threads (ustechautomations; not verified).
  - Neon's context is capped at 512K in Antigravity.
  - Bito: Hydrogen scored 66.1% in Gemini CLI vs 71.6% in Claude Code on hard sessions, so the harness changes results.
- **Quota:**
  - X user: "Neon Medium eats the weekly quota in 3–4 days"; a 5-hour Hydrogen High window can use about 25% of the weekly limit.
  - HN user irthomasthomas: "they reduced the quota for pro models from very generous down to zero."
  - Google publishes no numeric limits.
- **Hallucination and confident errors:**
  - Neon: 10 of 72 claims wrong on passive codebase Q&A (Theo).
  - Neon: a Reddit report of vision misreads (KBlip; not verified).
  - Hydrogen: misleading claims in long sessions (Bito).
  - The model card lists hallucination as a limitation.
- **Verbosity and latency:**
  - AA calls Antigravity CLI fast, but Neon xhigh is "very verbose": about 2,385 output tokens per SimpleBench question vs 575 for Opus 5.5 (Flavio Copes).
  - On AA's agent board, Hydrogen xhigh's wall time (32.1 min) was *longer* than Neon xhigh's (30.5 min).
- **Over-editing:** one forum report of Orchestrator rewriting whole files.
- **Over-claiming success:** "SUCCESS" was reported after denied commands (ai-muninn). Every's Argon code-review step closed in 30 ms in 17 of 38 runs.
- **Mislabelled models:** in one /swarm run, workers reported "gemini-4-argon-high" and charged Argon quota (ai-muninn).
- **Tool-call reliability:** one positive data point, 0.82% failure across more than 15,000 tool calls and 0.27% on 860 edits (ustechautomations; not verified). Google claims Hydrogen batches tool calls in parallel and "adapts better when tool calls fail" [OFF]. No looping reports were found for Gemini 4.
- **Hallucinated APIs:** no specific evidence found.

## 6. Gaps (searched, not found)

- Neon, Hydrogen and Fable 5.2 on EQ-Bench Creative Writing v3 and Longform.
- Any Gemini 4 Neon or Hydrogen SWE-bench Pro score.
- Neon, Hydrogen and Opus 5.5 on ARC-AGI-3.
- AA Coding Agent Index for Argon and Carbon.
- An official per-model Antigravity quota weight.
- OpenRouter data for Hydrogen.
- A dedicated Zvi review (AI #196 only says Neon feedback is "remarkably positive").
- Every's Neon or Hydrogen vibe checks.
- The full text of Every's Argon review (paywalled).
- Direct "stops early" evidence for Hydrogen.
- Independent evidence on Neon orchestrating non-Gemini sub-agents.

## 7. What this implies for routing (interpretation, kept separate from the facts above)

Assumptions: Antigravity on Google AI Pro or Ultra. **Argon is not available**, so creative-prose and high-stakes-writing should not route to Argon. Set the thinking level explicitly, because the Antigravity default is Medium.

| Category | Easy | Moderate | Hard | Very hard | Confidence |
|---|---|---|---|---|---|
| code-edit | Hydrogen high (cheapest credible option; GPT-6.2 Sol is cheaper still per AA) | Hydrogen high | Neon high, or Opus 5.5 / Fable 5.2 when correctness matters | Claude (Opus 5.5 / Fable 5.2). Neon xhigh is a reasonable second | Medium. Several independent boards agree Hydrogen ≈ Opus medium on short tasks and falls behind on long ones |
| debugging | Hydrogen high | Neon high (best bug-finding on AICD) | Neon xhigh or Opus 5.5 | Opus 5.5 / Fable 5.2; Neon as second opinion | Medium-low. The bug-finding lead is from one board; Bito shows Hydrogen missing failure modes |
| agentic-tool-task | Hydrogen high | Neon high | Neon xhigh is competitive (AA Coding Agent 59 vs Opus 58, at about half the cost), but TB 4.1 has Neon at 61.2% vs Claude at 65.8% | Claude | Medium. Benchmarks conflict and harness reliability complaints exist |
| design-or-review (UI) | Neon medium/high | Neon high | Neon high is acceptable; Claude Fable 5.2 / Opus 5.5 win on WebDev and DesignArena | Claude, with Neon as an alternative draft | Medium. Neon is the best Gemini for UI but not best overall; strongest for 3D |
| design-or-review (code review / architecture critique) | Neon high | Neon high | Neon xhigh as reviewer of Claude-written code | Neon xhigh plus Claude | Medium-low. Mostly opinion plus one board |
| quick-question | Hydrogen low/medium (fast: 6–12 s to first token) | Hydrogen high | n/a | n/a | Medium. AA latency data; no quality data at low |
| summarise-or-extract | Hydrogen medium/high | Hydrogen high or Neon medium | Neon high (long-context lead on GraphWalks is vendor-only; LiveBench Data Analysis Neon 85.3) | Neon high | Low-medium. Little independent evidence |
| high-stakes-writing | Not Gemini | Not Gemini | Not Gemini | Not Gemini | Medium. Claude leads EQ-Bench Longform; Argon (the best Gemini writer) is retired; Neon and Hydrogen are unmeasured on EQ-Bench |
| creative-prose | Not Gemini (Neon is #5 on Arena CW and could be a fallback) | Not Gemini | Not Gemini | Not Gemini | Medium |
| everyday-polish | Hydrogen medium is plausible on cost, but there is no direct evidence | — | — | — | Low |
| other | Hydrogen high as the cheap default | Neon high | Neon xhigh | Claude | Low |

Orchestrator (Neon + Hydrogen) is a reasonable mode for moderate-to-hard multi-file feature work when the aim is to save quota. Independent evidence shows quota and time savings against Neon xhigh, no measured quality gain, and no saving against Neon high alone.

## Main sources

- **Official:**
  - aistudio.google.com/docs/whats-new-gemini-4-neon
  - aistudio.google.com/docs/whats-new-gemini-4-hydrogen
  - aistudio.google.com/docs/models/gemini-4-argon
  - antigravity.google/docs/models
  - antigravity.google/blog/gemini-4-hydrogen-in-google-antigravity/
  - deepmind.google/models/model-cards/gemini-4-neon/
- **Independent:**
  - artificialanalysis.ai: leaderboards/models; models/gemini-4-neon and gemini-4-hydrogen; agents/coding-agents
  - tbench.ai/leaderboard
  - arena.ai/leaderboard: webdev, text, text/creative-writing
  - intelligence.ai/leaderboard/code/code
  - eqbench.com: creative_writing.html; creative_writing_longform.html
  - livebench.ai
  - vals.ai/benchmarks/vals_index
  - aicodingdaily.com/leaderboard
  - bito.ai/blog/gemini-4-hydrogen-vs-claude-opus-sonnet-haiku-sol/
  - ai-muninn.com/en/blog/antigravity-orchestrator-swarm-real-work
  - graphite.io/research/ai-tells-gemini-4-argon-update
- **Opinion:**
  - every.to/vibe-check/vc-gemini-4-argon-puts-google-back-on-the-frontier, and the podcast summary at finance.biggo.com/news/8b8c11e1abd40f65
  - newsletter.aiengineer.co/p/gemini-4-neon-is-incredible-should
  - flaviocopes.com/gemini-4-neon-review/
  - thezvi.substack.com/p/ai-196-the-return
  - discuss.ai.google.dev/t/…/202028
  - news.ycombinator.com/item?id=50552424
  - x.com/johnnie/status/2123285488631246925
  - x.com/Intelligence_ai/status/2129682372820169053
  - simonwillison.net/2026/Nov/20/llm-gemini/
  - venturebeat.com (Neon launch, 2026-11-18)
