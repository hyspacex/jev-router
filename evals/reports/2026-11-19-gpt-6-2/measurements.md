# GPT-6.2 admission measurements

Two fresh samples per case and arm, one request at a time. Scores are out of 10. Brackets are 95% case-bootstrap intervals (10,000 draws, seed 11). Latency is each case's median over its samples, then the median across cases. Differences are paired by case, candidate minus reference, with a centred paired bootstrap p. Failed or truncated replies score zero. No multiple-comparison correction.

## moderate: 13 of 13 cases complete

Lanes: moderate-work (mid route) for the Sol arms; frontier_medium for the Astra medium arms.


| Arm | Score | Without word caps | Total s | First answer s | Output tokens (median) | Failed |
|---|---|---|---|---|---|---|
| glm | 9.57 [9.13, 9.93] | 9.62 [9.22, 9.93] | 3.70 [2.49, 4.46] | 0.81 [0.74, 1.20] | 614 | 0 |
| sol61-low | 9.55 [9.13, 9.90] | 9.57 [9.19, 9.90] | 11.39 [7.76, 18.85] | 3.49 [2.05, 4.30] | 477 | 0 |
| sol62-low | 9.80 [9.51, 10.00] | 9.80 [9.51, 10.00] | 8.18 [5.09, 11.07] | 1.61 [1.51, 2.78] | 284 | 0 |
| astra6-medium | 9.20 [8.34, 9.87] | 9.22 [8.41, 9.87] | 12.42 [9.22, 20.45] | 3.59 [2.21, 6.83] | 450 | 0 |
| astra62-medium | 9.59 [9.17, 9.94] | 9.58 [9.15, 9.93] | 6.91 [6.02, 10.53] | 2.11 [1.79, 2.60] | 274 | 0 |

| Comparison | Score difference | Without word caps | p | Paired time ratio |
|---|---|---|---|---|
| sol62-low vs glm | +0.23 [-0.11, +0.57] | +0.17 [-0.13, +0.45] | 0.178 | 1.96 [1.53, 2.45] |
| sol62-low vs sol61-low | +0.25 [-0.14, +0.68] | +0.22 [-0.14, +0.61] | 0.248 | 0.59 [0.53, 0.74] |
| sol61-low vs glm | -0.02 [-0.16, +0.14] | -0.05 [-0.25, +0.14] | 0.825 | 3.22 [2.76, 4.17] |
| astra62-medium vs astra6-medium | +0.39 [-0.34, +1.21] | +0.36 [-0.34, +1.17] | 0.307 | 0.58 [0.53, 0.68] |
| astra6-medium vs glm | -0.37 [-1.12, +0.19] | -0.40 [-1.17, +0.19] | 0.300 | 3.47 [2.72, 4.73] |
| astra62-medium vs glm | +0.02 [-0.44, +0.37] | -0.04 [-0.45, +0.27] | 0.898 | 2.14 [1.81, 2.59] |

## faithful: 5 of 5 cases complete

Lanes: careful-moderate, high-consequence (text part only).


| Arm | Score | Without word caps | Total s | First answer s | Output tokens (median) | Failed |
|---|---|---|---|---|---|---|
| astra6-medium | 9.60 [9.03, 10.00] | 9.59 [9.02, 10.00] | 16.48 [4.97, 17.83] | 3.31 [1.59, 12.89] | 723 | 0 |
| astra62-medium | 9.50 [8.50, 10.00] | 9.50 [8.50, 10.00] | 11.03 [4.19, 15.99] | 2.01 [1.70, 11.27] | 428 | 0 |

| Comparison | Score difference | Without word caps | p | Paired time ratio |
|---|---|---|---|---|
| astra62-medium vs astra6-medium | -0.10 [-0.64, +0.33] | -0.09 [-0.64, +0.38] | 0.832 | 0.84 [0.67, 1.30] |

## vision: 4 of 4 cases complete

Lanes: vision-work, simple-vision fallback.


| Arm | Score | Without word caps | Total s | First answer s | Output tokens (median) | Failed |
|---|---|---|---|---|---|---|
| astra6-medium | 10.00 [10.00, 10.00] | 10.00 [10.00, 10.00] | 1.95 [1.63, 2.61] | 1.67 [1.33, 2.49] | 22 | 0 |
| astra62-medium | 10.00 [10.00, 10.00] | 10.00 [10.00, 10.00] | 2.81 [1.61, 3.10] | 2.56 [1.53, 2.90] | 22 | 0 |

| Comparison | Score difference | Without word caps | p | Paired time ratio |
|---|---|---|---|---|
| astra62-medium vs astra6-medium | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | 1.000 | 1.47 [0.62, 1.83] |

## hard: 11 of 11 cases complete

Lanes: hard-work.

### hard, all cases (11)

| Arm | Score | Without word caps | Total s | First answer s | Output tokens (median) | Failed |
|---|---|---|---|---|---|---|
| astra6-high | 9.12 [8.57, 9.59] | 9.12 [8.57, 9.58] | 23.83 [19.43, 36.33] | 7.37 [4.89, 12.66] | 1039 | 0 |
| astra62-high | 8.93 [8.23, 9.55] | 8.92 [8.23, 9.55] | 12.29 [9.77, 20.04] | 3.76 [2.19, 7.22] | 463 | 0 |
| sol62-xhigh | 8.91 [8.13, 9.59] | 8.89 [8.11, 9.58] | 23.62 [18.68, 36.56] | 15.45 [11.94, 25.76] | 1060 | 0 |

| Comparison | Score difference | Without word caps | p | Paired time ratio |
|---|---|---|---|---|
| astra62-high vs astra6-high | -0.19 [-0.75, +0.20] | -0.19 [-0.75, +0.20] | 0.528 | 0.55 [0.44, 0.73] |
| sol62-xhigh vs astra6-high | -0.22 [-0.57, +0.15] | -0.22 [-0.59, +0.15] | 0.237 | 0.96 [0.86, 1.13] |
| sol62-xhigh vs astra62-high | -0.02 [-0.62, +0.64] | -0.03 [-0.62, +0.64] | 0.930 | 1.89 [1.35, 2.26] |

### hard, checked cases (6)

| Arm | Score | Without word caps | Total s | First answer s | Output tokens (median) | Failed |
|---|---|---|---|---|---|---|
| astra6-high | 9.64 [9.37, 9.90] | 9.63 [9.34, 9.90] | 20.82 [9.30, 43.66] | 6.52 [3.86, 23.67] | 928 | 0 |
| astra62-high | 9.29 [8.12, 10.00] | 9.28 [8.11, 10.00] | 11.40 [6.90, 21.09] | 5.47 [2.35, 10.43] | 436 | 0 |
| sol62-xhigh | 9.41 [8.90, 9.83] | 9.39 [8.83, 9.83] | 21.86 [8.39, 47.41] | 15.32 [4.75, 37.35] | 1000 | 0 |

| Comparison | Score difference | Without word caps | p | Paired time ratio |
|---|---|---|---|---|
| astra62-high vs astra6-high | -0.35 [-1.38, +0.31] | -0.35 [-1.38, +0.31] | 0.595 | 0.56 [0.43, 0.95] |
| sol62-xhigh vs astra6-high | -0.23 [-0.67, +0.18] | -0.24 [-0.68, +0.17] | 0.312 | 1.00 [0.89, 1.10] |
| sol62-xhigh vs astra62-high | +0.12 [-0.63, +1.12] | +0.11 [-0.64, +1.11] | 0.849 | 1.76 [1.16, 2.41] |

### hard, judged cases (5)

| Arm | Score | Without word caps | Total s | First answer s | Output tokens (median) | Failed |
|---|---|---|---|---|---|---|
| astra6-high | 8.50 [7.60, 9.20] | 8.50 [7.60, 9.20] | 28.44 [21.74, 69.25] | 7.37 [3.62, 20.94] | 1246 | 0 |
| astra62-high | 8.50 [7.70, 9.00] | 8.50 [7.70, 9.00] | 17.30 [9.77, 50.47] | 3.40 [1.47, 19.45] | 476 | 0 |
| sol62-xhigh | 8.30 [6.90, 9.60] | 8.30 [6.90, 9.60] | 27.00 [18.68, 113.89] | 16.62 [11.94, 95.53] | 1235 | 0 |

| Comparison | Score difference | Without word caps | p | Paired time ratio |
|---|---|---|---|---|
| astra62-high vs astra6-high | +0.00 [-0.30, +0.30] | +0.00 [-0.30, +0.30] | 1.000 | 0.55 [0.38, 0.73] |
| sol62-xhigh vs astra6-high | -0.20 [-0.80, +0.40] | -0.20 [-0.80, +0.40] | 0.559 | 0.88 [0.74, 1.64] |
| sol62-xhigh vs astra62-high | -0.20 [-1.00, +0.60] | -0.20 [-1.00, +0.60] | 0.637 | 1.91 [1.22, 3.43] |

## hardest: 11 of 11 cases complete

Lanes: hardest-work.

### hardest, all cases (11)

| Arm | Score | Without word caps | Total s | First answer s | Output tokens (median) | Failed |
|---|---|---|---|---|---|---|
| astra6-xhigh | 9.35 [8.73, 9.82] | 9.35 [8.73, 9.82] | 52.71 [43.85, 97.90] | 40.57 [31.21, 61.41] | 2218 | 0 |
| astra62-xhigh | 9.18 [8.56, 9.70] | 9.18 [8.55, 9.70] | 21.87 [13.97, 32.32] | 11.63 [7.60, 27.95] | 772 | 0 |

| Comparison | Score difference | Without word caps | p | Paired time ratio |
|---|---|---|---|---|
| astra62-xhigh vs astra6-xhigh | -0.17 [-0.45, +0.09] | -0.17 [-0.45, +0.09] | 0.238 | 0.39 [0.32, 0.58] |

### hardest, checked cases (6)

| Arm | Score | Without word caps | Total s | First answer s | Output tokens (median) | Failed |
|---|---|---|---|---|---|---|
| astra6-xhigh | 9.94 [9.81, 10.00] | 9.93 [9.79, 10.00] | 49.75 [17.43, 114.07] | 35.89 [13.04, 92.85] | 2146 | 0 |
| astra62-xhigh | 9.67 [9.33, 9.94] | 9.66 [9.33, 9.93] | 19.65 [8.49, 41.07] | 10.71 [4.84, 31.66] | 712 | 0 |

| Comparison | Score difference | Without word caps | p | Paired time ratio |
|---|---|---|---|---|
| astra62-xhigh vs astra6-xhigh | -0.27 [-0.60, +0.00] | -0.27 [-0.60, +0.00] | 0.154 | 0.40 [0.31, 0.72] |

### hardest, judged cases (5)

| Arm | Score | Without word caps | Total s | First answer s | Output tokens (median) | Failed |
|---|---|---|---|---|---|---|
| astra6-xhigh | 8.65 [7.65, 9.40] | 8.65 [7.65, 9.40] | 59.21 [43.85, 178.98] | 42.26 [33.61, 133.37] | 2598 | 0 |
| astra62-xhigh | 8.60 [7.60, 9.60] | 8.60 [7.60, 9.60] | 22.06 [13.97, 103.13] | 11.63 [7.60, 75.66] | 793 | 0 |

| Comparison | Score difference | Without word caps | p | Paired time ratio |
|---|---|---|---|---|
| astra62-xhigh vs astra6-xhigh | -0.05 [-0.55, +0.35] | -0.05 [-0.55, +0.35] | 0.824 | 0.37 [0.29, 0.58] |

