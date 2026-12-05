| Config | Runs | Reps | Task success | Steps | Back-tracks | Abandoned | Cost / run (USD) | Latency (s) |
|---|---|---|---|---|---|---|---|---|
| C1 | 30 | 3 | 100% ± 0% | 6.4 ± 0.4 | 0.07 ± 0.06 | 0% ± 0% | 0.00047 ± 0.00003 | 25.0 ± 1.4 |
| C2-low | 30 | 3 | 97% ± 6% | 5.2 ± 0.6 | 0.13 ± 0.06 | 0% ± 0% | 0.00026 ± 0.00003 | 19.0 ± 0.6 |
| C2-high | 30 | 3 | 100% ± 0% | 4.9 ± 0.6 | 0.07 ± 0.06 | 0% ± 0% | 0.00029 ± 0.00003 | 17.7 ± 1.4 |
| C3-low | 30 | 3 | 83% ± 12% | 4.7 ± 0.1 | 0.00 ± 0.00 | 20% ± 17% | 0.00043 ± 0.00007 | 22.4 ± 2.7 |
| C3-high | 30 | 3 | 90% ± 10% | 4.4 ± 0.4 | 0.03 ± 0.06 | 7% ± 6% | 0.00027 ± 0.00004 | 16.5 ± 0.3 |

Paired Wilcoxon signed-rank tests across tasks (pairs = per-task means):

| Comparison | A | B | Metric | Pairs | Statistic | p | Direction | Note |
|---|---|---|---|---|---|---|---|---|
| C1 vs C2 | C1 | C2-low | success | 10 | 0.0 | 1.000 | B<A (mean) | limitation: only 1 non-zero pairs; smallest attainable two-sided exact p = 1.000 |
| C1 vs C2 | C1 | C2-low | steps | 10 | 0.0 | 0.125 | B<A (mean) | limitation: only 4 non-zero pairs; smallest attainable two-sided exact p = 0.125 |
| C1 vs C2 | C1 | C2-high | success | 10 | n/a | n/a | no difference | not computable: all paired differences are zero |
| C1 vs C2 | C1 | C2-high | steps | 10 | 0.0 | 0.250 | B<A (mean) | limitation: only 3 non-zero pairs; smallest attainable two-sided exact p = 0.250 |
| C1 vs C3 | C1 | C3-low | success | 10 | 0.0 | 0.250 | B<A (mean) | limitation: only 3 non-zero pairs; smallest attainable two-sided exact p = 0.250 |
| C1 vs C3 | C1 | C3-low | steps | 10 | 8.0 | 0.688 | B<A (mean) |  |
| C1 vs C3 | C1 | C3-high | success | 10 | 0.0 | 0.500 | B<A (mean) | limitation: only 2 non-zero pairs; smallest attainable two-sided exact p = 0.500 |
| C1 vs C3 | C1 | C3-high | steps | 10 | 0.0 | 0.125 | B<A (mean) | limitation: only 4 non-zero pairs; smallest attainable two-sided exact p = 0.125 |
| C2 vs C3 (key) | C2-low | C3-low | success | 10 | 2.0 | 0.500 | B<A (mean) | limitation: only 4 non-zero pairs; smallest attainable two-sided exact p = 0.125 |
| C2 vs C3 (key) | C2-low | C3-low | steps | 10 | 5.0 | 0.562 | B<A (mean) | limitation: only 5 non-zero pairs; smallest attainable two-sided exact p = 0.062 |
| C2 vs C3 (key) | C2-high | C3-high | success | 10 | 0.0 | 0.500 | B<A (mean) | limitation: only 2 non-zero pairs; smallest attainable two-sided exact p = 0.500 |
| C2 vs C3 (key) | C2-high | C3-high | steps | 10 | 0.0 | 0.250 | B<A (mean) | limitation: only 3 non-zero pairs; smallest attainable two-sided exact p = 0.250 |
