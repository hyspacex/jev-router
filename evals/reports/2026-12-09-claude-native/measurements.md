# Claude Code native-lane measurements

Whole `claude -p` sessions, one per task, model, effort and repeat; a cell completes when the task's hidden check exits 0. Capped cells count as not completed; error cells are excluded from rates. Rate brackets are Wilson 95%. Paired differences are by task (mean over repeats), arm minus reference, with 95% task-bootstrap brackets (10,000 draws, seed 11). Time and cost ratios are per-task medians, arm / reference, then the median over tasks. Cost is Claude Code's list-price `total_cost_usd`, not subscription billing. No multiple-comparison correction.

## hard

| Arm | n | Completion | Wall s | Cost $ | Out tok | Turns | Cap | Err |
|---|---|---|---|---|---|---|---|---|
| fable-5-2:high | 3 | 1.00 [0.44, 1.00] | 215 | 1.260 | 19434 | 9 | 0 | 0 |
| fable-5-2:low | 2 | 1.00 [0.34, 1.00] | 60 | 0.450 | 5962 | 4 | 0 | 0 |
| fable-5-2:medium | 3 | 1.00 [0.44, 1.00] | 72 | 0.467 | 6667 | 5 | 0 | 0 |
| fable-5-2:xhigh | 4 | 1.00 [0.51, 1.00] | 659 | 3.714 | 59370 | 18 | 0 | 0 |
| opus-5-5:high | 4 | 1.00 [0.51, 1.00] | 123 | 0.520 | 14459 | 12 | 0 | 0 |
| opus-5-5:low | 4 | 1.00 [0.51, 1.00] | 29 | 0.132 | 3340 | 4 | 0 | 0 |
| opus-5-5:medium | 4 | 1.00 [0.51, 1.00] | 104 | 0.410 | 11862 | 8 | 0 | 0 |
| opus-5-5:xhigh | 2 | 1.00 [0.34, 1.00] | 321 | 1.088 | 32190 | 17 | 0 | 0 |

| Arm vs reference | Tasks | Difference | Better/worse | Wall ratio | Cost ratio |
|---|---|---|---|---|---|
| fable-5-2:high vs opus-5-5:high | 2 | +0.00 [+0.00, +0.00] | 0/0 | 1.76 | 2.73 |
| fable-5-2:medium vs opus-5-5:high | 3 | +0.00 [+0.00, +0.00] | 0/0 | 0.80 | 1.35 |
| fable-5-2:xhigh vs opus-5-5:high | 2 | +0.00 [+0.00, +0.00] | 0/0 | 6.43 | 7.43 |
| opus-5-5:low vs opus-5-5:high | 3 | +0.00 [+0.00, +0.00] | 0/0 | 0.36 | 0.36 |
| opus-5-5:medium vs opus-5-5:high | 2 | +0.00 [+0.00, +0.00] | 0/0 | 0.67 | 0.68 |
| opus-5-5:xhigh vs opus-5-5:high | 1 | +0.00 [+0.00, +0.00] | 0/0 | 2.32 | 1.90 |
| fable-5-2:high vs opus-5-5:medium | 2 | +0.00 [+0.00, +0.00] | 0/0 | 1.91 | 3.50 |
| fable-5-2:low vs opus-5-5:medium | 2 | +0.00 [+0.00, +0.00] | 0/0 | 0.69 | 1.46 |
| fable-5-2:medium vs opus-5-5:medium | 1 | +0.00 [+0.00, +0.00] | 0/0 | 0.98 | 1.63 |
| fable-5-2:xhigh vs opus-5-5:medium | 3 | +0.00 [+0.00, +0.00] | 0/0 | 4.07 | 9.25 |
| opus-5-5:high vs opus-5-5:medium | 2 | +0.00 [+0.00, +0.00] | 0/0 | 1.55 | 1.54 |
| opus-5-5:low vs opus-5-5:medium | 3 | +0.00 [+0.00, +0.00] | 0/0 | 0.52 | 0.58 |
| opus-5-5:xhigh vs opus-5-5:medium | 2 | +0.00 [+0.00, +0.00] | 0/0 | 3.06 | 2.64 |

| Task | fable-5-2:high | fable-5-2:low | fable-5-2:medium | fable-5-2:xhigh | opus-5-5:high | opus-5-5:low | opus-5-5:medium | opus-5-5:xhigh |
|---|---|---|---|---|---|---|---|---|
| h1-billing-proration | - | 1/1 | - | 1/1 | - | 1/1 | 1/1 | 1/1 |
| h2-incremental-build | - | - | 1/1 | 1/1 | 1/1 | 1/1 | - | - |
| h3-room-allocator | 1/1 | - | 1/1 | - | 1/1 | 1/1 | 1/1 | - |
| h4-ignore-spec | - | - | - | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| h5-async-pool | 1/1 | 1/1 | - | 1/1 | - | - | 1/1 | - |
| h6-logstat-turns | 1/1 | - | 1/1 | - | 1/1 | - | - | - |

