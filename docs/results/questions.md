# Canary: pre-registered questions

**Written on 2026-12-10, before any risk forecast or backtest result exists.**
The git commit time of this file is the proof. Nothing here may be edited after Phase 5 starts.
A later change is added as a new dated section marked **"Amendment (post-hoc)"** and is reported as post-hoc.

## 0. Shared setup

| Item | Frozen value |
|---|---|
| Portfolio | The fund in [ADR 0014](../adr/0014-holdings-and-weights.md): ₹100 crore paper NAV, monthly rebalance |
| Loss on day T | − hypothetical P&L on day T, in INR (`gold.pnl_hypothetical`) |
| Holding period | 1 trading day |
| Levels | VaR at 99%. ES at 97.5%. Each method also outputs VaR at 97.5%, for the FZ0 score only (see §1.3) |
| Breach | loss on day T > VaR 99% forecast made for day T |
| Data history | Starts 2011-01-03. 2011-2012 is warm-up only, never scored |
| Development window | Forecasts for 2013-01-01 to 2024-12-31 (about 3,000 days) |
| Locked window | 2025-01-01 to 2026-11-30. Opened once, by `canary open-locked`, in Phase 9 |
| No look-ahead | A forecast for day T uses only data known by the morning after day T−1 |
| Seeds | Every random step uses seed 42 |

## 1. Q1: which method gives the most reliable 99% VaR and 97.5% ES?

### 1.1 Methods (frozen settings, no tuning)
| # | Method | Settings |
|---|---|---|
| M1a | Historical Simulation | Last 250 days of returns, applied to today's positions |
| M1b | Historical Simulation | Last 500 days |
| M2 | Normal variance-covariance | Sample covariance of the last 500 days |
| M3 | EWMA (RiskMetrics) | λ = 0.94, normal quantiles |
| M4 | EWMA + Student-t | λ = 0.94 covariance; degrees of freedom fitted by maximum likelihood on the last 500 days of portfolio returns, refit on the first trading day of each month |
| M5 | Filtered Historical Simulation | Each asset's returns divided by its EWMA (λ = 0.94) volatility over the last 500 days, then rescaled to today's volatility |
| M6 | Monte Carlo, t-copula | EWMA (λ = 0.94) covariance, Cholesky decomposition, Student-t shocks with the M4 degrees of freedom, 100,000 scenarios, seed 42 |

That gives 7 method variants. Each method maps every holding to its risk factor: the price in INR, so FX risk is included.

### 1.2 Tests (each written by us and checked against a textbook example in Phase 6)
| Test | Null hypothesis | Rejects when |
|---|---|---|
| Kupiec POF | Breach rate = 1% | p < 5% after correction |
| Christoffersen independence | Breaches do not cluster | p < 5% after correction |
| Christoffersen conditional coverage | Both of the above | p < 5% after correction |
| Basel traffic light | Per calendar year (about 250 days) | 10 or more breaches = red year |
| Acerbi-Szekely Z2 (ES) | ES is right on average | Z2 < −0.70, the published 5% critical value at 97.5% |
| FZ0 score (Patton, Ziegel and Chen 2019) | Ranks methods; lower is better | Not a pass/fail test |
| Diebold-Mariano | Two methods' average FZ0 scores are equal | Two-sided p < 5% after correction |

### 1.3 Why the FZ0 score uses VaR 97.5%
FZ0 scores a VaR and an ES at the **same** level. So FZ0 uses each method's VaR 97.5% with its ES 97.5%.
The coverage tests still use VaR 99%.

### 1.4 Multiple testing
- **Significance level:** 5% for every test.
- **Correction:** Holm-Bonferroni.
- **Gate family:** the Kupiec, independence and conditional-coverage p-values for all 7 variants, 21 tests in total.
- **Diebold-Mariano family:** the tests comparing the leader with every other gate-passing method.
- **Z2:** compared with its fixed published critical value, so it is outside the Holm families.
- **DM variance:** Newey-West, with lag ⌊4·(T/100)^(2/9)⌋.

### 1.5 Decision rule ("gate then score")
1. **Gate.** On 2013-2024, a method passes if Kupiec, independence, conditional coverage and Z2 are all not rejected, and it has no red traffic-light year.
2. **Score.** Among the methods that pass, the lowest average FZ0 score is the **development winner**.
3. **Is the gap real?** A Diebold-Mariano test compares the winner with each other passer. If the gap is not significant, the report says "winner by score, not significantly better than X".
4. **No passer.** If no method passes the gate, the report says so plainly, and the lowest FZ0 score is named "best of a failing set".

### 1.6 Locked window (Phase 9)
1. Open the window once, run all 7 variants exactly as frozen, and report every result.
2. **The headline:** does the development winner still pass the gate on 2025-01 to 2026-11?
3. There is no re-ranking and no re-tuning. Any later change is labelled "post-hoc".
4. **Honesty note:** at 99%, about 480 days gives only about 5 expected breaches, so this is weak evidence. The report gives the breach count with its exact binomial 95% interval.

## 2. Q2: does LightGBM volatility forecasting beat GARCH once it is plugged into VaR?

### 2.1 What is forecast
The next-day volatility of the **portfolio return**, which is then fed into M5 in place of its EWMA scaling.

### 2.2 Baseline: GARCH(1,1)
- Student-t innovations.
- Fitted by maximum likelihood on the last 1,000 days.
- Refit on the first trading day of each month.

### 2.3 LightGBM
**Point-in-time features, all known by the morning of day T:**
- Realised volatility of the portfolio over 5, 22 and 66 days.
- Absolute return on day T−1.
- US VIX, `VIXCLS` from FRED. Lagged one day, because it closes after the NSE.
- India VIX, `^INDIAVIX`.
- Day of week.

**Target:** the log of the absolute portfolio return on day T.

**Training:**
- An expanding window from 2011-01-03 up to the forecast date.
- Retrained on the first trading day of each month.
- Fixed hyperparameters: 200 trees, learning rate 0.05, 15 leaves, seed 42.
- No tuning on the development window. One sanity fit on 2011-2012 only is allowed.

**Leakage test:** a unit test shifts every feature forward by one day and checks that the forecast for day T is unchanged until day T's data is added.

### 2.4 Keep-ML rule
M5+LightGBM is kept only if **both** of these hold on 2013-2024:
1. Its average FZ0 score is lower than M5+GARCH, with a one-sided Diebold-Mariano p < 0.05.
2. It passes every gate test that M5+GARCH passes.

Otherwise the result is reported as **"no gain from ML"**, which is an accepted outcome.

## 3. Q3: at what scale does Spark beat NumPy or DuckDB on this hardware?

| Item | Frozen value |
|---|---|
| Workload | The M6 simulation: generate correlated t shocks, revalue the portfolio, take VaR 99% and ES 97.5% |
| Engines | NumPy, DuckDB, PySpark (local, Docker) |
| Scenario counts | 10k, 100k, 1M, 10M |
| Portfolio sizes | 11 assets (the real fund), then 100 and 1,000 synthetic assets |
| Repeats | 1 warm-up run, then 5 timed runs; report the median wall time |
| Memory | Peak RAM of the process tree |
| Cut-off | A cell stops if it runs out of RAM or takes more than 30 minutes, and it is reported as "did not finish" |
| Correctness | At 1M scenarios or more, each engine's VaR must be within 2% of NumPy's |
| Hardware | CPU, cores, RAM and OS are recorded next to the results |
| Answer | The smallest cell where Spark's median time beats both other engines, or "never on this hardware" |
| Bottleneck | One real Spark bottleneck is found in the Spark UI, fixed, and measured before and after |

## 4. What we will never claim
- That any method is "regulation-compliant", or that this is a Basel or FRTB capital number.
- Investment advice, or that the fund is a real or recommended portfolio.
- That a method is better in general. The results hold only for this fund and these dates.
- That a non-significant gap is a real difference.
- That the locked-window result is strong proof, given its few breaches.
- That Spark is faster in general. The answer holds only for this laptop and this workload.
- Any result from a setting changed after this file, unless it is labelled post-hoc.

## Amendment (post-hoc), 2026-12-10: bond holding waits for 500 days of history
- **What changed:** the India bond weight stays in CASH until its ETF (LTGILTBEES) has 500 daily returns. It is now bought on 2020-05-01, not 2018-06-01.
- **Why:** the ETF's prices start on 2018-05-14. M1a needs 250 days of returns and M2-M6 need 500, so no method could forecast from June 2018 to mid-2020.
- **When:** found by the first backtest run, which stopped with an error before producing any result. No breach count, test or score had been seen.
- **Effect:** gold positions and hypothetical P&L were rebuilt. Details: [ADR 0016](../adr/0016-backtest-conventions.md).

## Amendment (post-hoc), 2026-12-10: GARCH fits on fewer than 1,000 days early on
- **What changed:** GARCH fits on up to the last 1,000 days and at least 500. Until about 2015 fewer than 1,000 days exist, so it uses all of them.
- **Why:** the data starts on 2011-01-03, so the first Q2 forecasts in January 2013 have only about 500 days of history.
- **When:** decided before the first Q2 run finished. No Q2 forecast, test or score had been seen.
- **Also fixed then (not in §2):** how the forecast plugs into M5, the return series, and how log|return| becomes a volatility. Details: [ADR 0018](../adr/0018-q2-volatility-study.md).
