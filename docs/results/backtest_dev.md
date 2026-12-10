# Phase 6: Q1 development backtest (2013-01-01 to 2024-12-31)

Each day's forecast uses only data up to the close of the day before. Breach = loss > VaR 99%.
Tests at 5%, Holm-adjusted over all 21 coverage tests; Z2 fails below -0.7.
Rules: [questions.md](questions.md) §1.5. Charts: [backtest_breaches.png](backtest_breaches.png), [backtest_yearly.png](backtest_yearly.png).

| Method | Days | Breaches (exp.) | Rate, 95% CI | Kupiec p (Holm) | Indep. p (Holm) | Cond. cov. p (Holm) | Yellow / red years | Z2 | FZ0 | Gate |
|---|---|---|---|---|---|---|---|---|---|---|
| M1a | 3110 | 52 (31.1) | 1.67% [1.25%, 2.19%] | 0.001 (0.007) | 0.000 (0.000) | 0.000 (0.000) | 4 / 1 | -0.39 | 17.4620 | **fail** |
| M1b | 3110 | 41 (31.1) | 1.32% [0.95%, 1.78%] | 0.089 (0.356) | 0.000 (0.000) | 0.000 (0.000) | 2 / 1 | -0.15 | 17.5030 | **fail** |
| M2 | 3110 | 54 (31.1) | 1.74% [1.31%, 2.26%] | 0.000 (0.003) | 0.000 (0.000) | 0.000 (0.000) | 2 / 2 | -0.40 | 17.5312 | **fail** |
| M3 | 3110 | 50 (31.1) | 1.61% [1.20%, 2.11%] | 0.002 (0.016) | 0.001 (0.012) | 0.000 (0.001) | 7 / 0 | -0.47 | 17.2332 | **fail** |
| M4 | 3110 | 35 (31.1) | 1.13% [0.79%, 1.56%] | 0.491 (1.000) | 0.007 (0.053) | 0.020 (0.119) | 2 / 0 | -0.28 | 17.2164 | pass |
| M5 | 3110 | 33 (31.1) | 1.06% [0.73%, 1.49%] | 0.735 (1.000) | 0.000 (0.004) | 0.001 (0.014) | 2 / 0 | -0.09 | 17.2667 | **fail** |
| M6 | 3110 | 36 (31.1) | 1.16% [0.81%, 1.60%] | 0.389 (1.000) | 0.008 (0.055) | 0.020 (0.119) | 2 / 0 | -0.36 | 17.2188 | pass |

## Verdict

Development winner (lowest FZ0 among passers): **M4**.
- not significantly better than M6 (DM -1.53, p 0.127, Holm 0.127)

## Breaches per calendar year (green 0-4, yellow 5-9, red 10+)

| Year | M1a | M1b | M2 | M3 | M4 | M5 | M6 |
|---|---|---|---|---|---|---|---|
| 2013 | 6 Y | 2 | 3 | 3 | 3 | 3 | 3 |
| 2014 | 1 | 1 | 2 | 2 | 2 | 1 | 2 |
| 2015 | 8 Y | 8 Y | 9 Y | 7 Y | 5 Y | 4 | 6 Y |
| 2016 | 2 | 2 | 5 Y | 5 Y | 4 | 2 | 4 |
| 2017 | 2 | 0 | 0 | 2 | 0 | 0 | 0 |
| 2018 | 6 Y | 8 Y | 11 R | 5 Y | 4 | 4 | 4 |
| 2019 | 1 | 1 | 3 | 2 | 2 | 2 | 2 |
| 2020 | 10 R | 12 R | 14 R | 8 Y | 7 Y | 6 Y | 7 Y |
| 2021 | 2 | 0 | 0 | 5 Y | 2 | 1 | 2 |
| 2022 | 4 | 4 | 4 | 5 Y | 2 | 2 | 2 |
| 2023 | 3 | 0 | 0 | 1 | 1 | 3 | 1 |
| 2024 | 7 Y | 3 | 3 | 5 Y | 3 | 5 Y | 3 |

Honesty note: one year at 99% gives about 2.5 expected breaches, so single years prove little; these results hold only for this fund and these dates.
