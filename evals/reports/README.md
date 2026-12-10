# Evaluation reports

Dated runs, newest first. Each report directory holds its plan or method, the
measurements with their intervals, a manifest, and the scripts that produced
them. Live scripts spend provider quota; reply text stays in the git-ignored
`evals/.cache/`. Verdicts that change the model pool are recorded in
[POOL.md](../../POOL.md), and classifier changes in
[EXPERIMENTS.md](../EXPERIMENTS.md).

| Report | Question | Outcome |
| --- | --- | --- |
| [2026-12-09 Claude and Gemini native lanes](2026-12-09-claude-native/SUMMARY.md) | Where do Opus 5.5, Fable 5.2 and the Gemini 4 models belong in the native lanes? | 26 Claude Code sessions all passed, so effort and Fable bought cost, not passes; the run stopped at the quota guard. Opus keeps its lanes, Fable high is the escalation rung, Hydrogen takes the volume lanes, Neon leads design, Opus leads writing, and Carbon replaces Argon. Gemini placed from public evidence. |
| [2026-11-19 GPT-6.2 Astra and Sol](2026-11-19-gpt-6-2/SUMMARY.md) | Do GPT-6.2 Astra and Sol earn places in the pool, lane by lane? | Astra 6.2 takes the default and hardest routes by owner decision; Sol 6.2 low leads the moderate-text fallbacks; both join hard-work as equivalents. |
| [2026-10-27 DeepSeek rerun](2026-10-27-deepseek-rerun/SUMMARY.md) | Does DeepSeek V4.1 Flash 1017 beat GLM-5.3 on easy and moderate text when reasoning, grading and load are fair? | No change: level on quality, slower because it always reasons. |
| [2026-10-27 model refresh](2026-10-27-model-refresh/SUMMARY.md) | Do DeepSeek 1017 or GPT-6.1 Sol earn a place in the pool? | Sol 6.1 low added as a moderate-text fallback. Its DeepSeek part is re-examined by the rerun. |
| [2026-09-20 GLM tool pilot](2026-09-20-glm-tool-pilot/summary.md) | Can GLM-5.3 handle tool-driven coding sessions? | Pilot pass on the bounded tasks; broad tool qualification inconclusive. |
| [2026-09-20 GLM effort](2026-09-20-glm-effort/summary.md) | Which GLM effort qualifies for moderate tool routing? | Deployed, after a shuffled-label control discrepancy was resolved. |
| [2026-09-19 session pilot](2026-09-19-session-pilot/summary.md) | Fixed model, simple rules or Jev, over eight coding tasks? | 24 of 24 sessions passed; adaptive effort was off. |
| [2026-09-19 outcome benchmark](2026-09-19-outcome-benchmark/outcomes.md) | Which route gives an adequate answer most cheaply, case by case? | 19 of 58 cases finished before the run stopped itself; the fast model is best at effort none. |
| [2026-09-19 classifier run](../results/20260919-081432/summary.md) | How accurately do Jev's answers route the 271 labelled cases? | The final classifier eval of that day, kept in `evals/results/`; later classifier changes are in EXPERIMENTS.md. |

Do not read an older report as a measurement of the current configuration.
