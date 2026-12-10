# Phase 8: Q2 volatility study (2013-01-01 to 2024-12-31)

Both variants are M5 as portfolio FHS; only tomorrow's volatility differs (ADR 0018). Rules: [questions.md](questions.md) §2. M5 with its own EWMA scaling is in [backtest_dev.md](backtest_dev.md).
Holm over the 6 coverage tests of these two variants; Z2 fails below -0.7.

| Variant | Days | Breaches (exp.) | Kupiec p (Holm) | Indep. p (Holm) | Cond. cov. p (Holm) | Yellow / red years | Z2 | FZ0 | Gate |
|---|---|---|---|---|---|---|---|---|---|
| M5+GARCH | 3110 | 32 (31.1) | 0.872 (0.872) | 0.000 (0.001) | 0.001 (0.002) | 3 / 0 | 0.00 | 17.2454 | **fail** |
| M5+LGBM | 3110 | 156 (31.1) | 0.000 (0.000) | 0.000 (0.000) | 0.000 (0.000) | 4 / 8 | -3.28 | 18.6838 | **fail** |

## Decision (keep-ML rule, §2.4)

1. Lower average FZ0 than M5+GARCH: **no**; one-sided Diebold-Mariano DM 5.12, p 1.000 (needs < 0.05).
2. Fails a gate test that M5+GARCH passes: **Kupiec, Z2, no red year**.

**Verdict: no gain from ML.**

## Breaches per calendar year

| Year | M5+GARCH | M5+LGBM |
|---|---|---|
| 2013 | 3 | 23 |
| 2014 | 2 | 14 |
| 2015 | 4 | 16 |
| 2016 | 2 | 6 |
| 2017 | 0 | 10 |
| 2018 | 5 | 7 |
| 2019 | 2 | 5 |
| 2020 | 7 | 15 |
| 2021 | 1 | 14 |
| 2022 | 1 | 16 |
| 2023 | 0 | 9 |
| 2024 | 5 | 21 |

Why ML lost (a diagnosis, not a change to the rule): see [ADR 0018](../adr/0018-q2-volatility-study.md).

Honesty note: development window only; the locked window (Phase 9) decides the final Q2 answer.
