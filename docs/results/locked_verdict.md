# Phase 9: locked-window verdict (2025-01-01 to 2026-11-30)

Opened once by `canary open-locked`, methods frozen at commit `a516d6976b0c6926e3cfc4b5776db47b72113239` ([log](locked_log.md)).
Rules: [questions.md](questions.md) §1.6 for Q1 (no re-ranking, no re-tuning) and [ADR 0019](../adr/0019-locked-window-opening.md) for Q2. Breach = loss > VaR 99%.

## Q1: final answer

**The development winner M4 still passes the gate on the locked window.** It had 6 breaches in 497 days (5.0 expected; rate 1.21%, exact 95% CI [0.44%, 2.61%]).

All 7 variants, run exactly as frozen. Holm over the 21 coverage tests; Z2 fails below -0.7. Shown for completeness, not re-ranked.

| Method | Days | Breaches (exp.) | Rate, exact 95% CI | Kupiec p (Holm) | Indep. p (Holm) | Cond. cov. p (Holm) | Yellow / red years | Z2 | FZ0 | Gate |
|---|---|---|---|---|---|---|---|---|---|---|
| M1a | 497 | 3 (5.0) | 0.60% [0.12%, 1.75%] | 0.338 (1.000) | 0.009 (0.156) | 0.021 (0.318) | 0 / 0 | 0.06 | 18.0107 | pass |
| M1b | 497 | 4 (5.0) | 0.80% [0.22%, 2.05%] | 0.651 (1.000) | 0.000 (0.002) | 0.001 (0.010) | 0 / 0 | 0.09 | 18.0584 | **fail** |
| M2 | 497 | 4 (5.0) | 0.80% [0.22%, 2.05%] | 0.651 (1.000) | 0.000 (0.002) | 0.001 (0.010) | 0 / 0 | 0.21 | 18.0589 | **fail** |
| M3 | 497 | 8 (5.0) | 1.61% [0.70%, 3.15%] | 0.209 (1.000) | 0.110 (1.000) | 0.127 (1.000) | 1 / 0 | -0.20 | 17.9640 | pass |
| M4 | 497 | 6 (5.0) | 1.21% [0.44%, 2.61%] | 0.653 (1.000) | 0.054 (0.762) | 0.142 (1.000) | 0 / 0 | -0.07 | 17.9548 | pass |
| M5 | 497 | 4 (5.0) | 0.80% [0.22%, 2.05%] | 0.651 (1.000) | 0.020 (0.313) | 0.059 (0.762) | 0 / 0 | 0.37 | 17.9900 | pass |
| M6 | 497 | 6 (5.0) | 1.21% [0.44%, 2.61%] | 0.653 (1.000) | 0.054 (0.762) | 0.142 (1.000) | 0 / 0 | -0.08 | 17.9560 | pass |

Breaches per calendar year (2026 runs to 30 November):

| Year | M1a | M1b | M2 | M3 | M4 | M5 | M6 |
|---|---|---|---|---|---|---|---|
| 2025 | 2 | 4 | 4 | 3 | 3 | 2 | 3 |
| 2026 | 1 | 0 | 0 | 5 | 3 | 2 | 3 |

## Q2: final answer

**No gain from ML** (the development verdict stands, ADR 0019). On the locked window the keep-ML rule would not keep M5+LGBM, so it agrees with the development verdict: lower FZ0 no, one-sided DM 1.52, p 0.936; gate tests lost: Kupiec, conditional coverage, Z2.

Holm over the 6 coverage tests of these two.

| Method | Days | Breaches (exp.) | Rate, exact 95% CI | Kupiec p (Holm) | Indep. p (Holm) | Cond. cov. p (Holm) | Yellow / red years | Z2 | FZ0 | Gate |
|---|---|---|---|---|---|---|---|---|---|---|
| M5+GARCH | 497 | 4 (5.0) | 0.80% [0.22%, 2.05%] | 0.651 (0.651) | 0.020 (0.078) | 0.059 (0.120) | 0 / 0 | 0.24 | 17.9810 | pass |
| M5+LGBM | 497 | 13 (5.0) | 2.62% [1.40%, 4.43%] | 0.003 (0.013) | 0.040 (0.120) | 0.001 (0.008) | 2 / 0 | -0.85 | 18.1470 | **fail** |

Breaches per calendar year:

| Year | M5+GARCH | M5+LGBM |
|---|---|---|
| 2025 | 2 | 6 |
| 2026 | 2 | 7 |

Honesty note (questions.md §1.6, §4): about 480 days at 99% gives only about 5 expected breaches, so this is weak evidence either way. Results hold only for this fund and these dates.
