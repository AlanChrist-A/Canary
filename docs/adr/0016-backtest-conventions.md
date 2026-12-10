# ADR 0016: Backtest conventions (Phase 6)

**Date:** 2026-12-10 · **Status:** Accepted. Chosen by the user before the backtest result was read. It adds details that [questions.md](../results/questions.md) leaves open; the one rule it bends is marked.

| Item | Choice | Why |
|---|---|---|
| Days scored | Every day T with a hypothetical P&L from 2013-01-01 to 2024-12-31; the forecast is made at the close of the trading day before T on the union calendar | "Forecast for day T uses data known by the morning after T−1" |
| Engine look-ahead guard | The engine passes each method only `returns.loc[:as_of]` | No method can peek, even by mistake |
| Z2 tail days | Loss > VaR 97.5% (same level as ES) | As in Acerbi and Szekely; the −0.70 critical value assumes it |
| Traffic light | Breaches per calendar year of the forecast day | "Per calendar year (about 250 days)" |
| Breach-rate interval | Exact (Clopper-Pearson) 95% interval | The honesty note asks for the uncertainty |
| Diebold-Mariano | Only between gate passers; skipped when there are fewer than two | §1.5 compares the winner with other passers only |
| Textbook checks | Basel 1996 table, Kupiec non-rejection regions (510 and 1,000 days, and the 255-day upper limit), hand-worked Christoffersen, DM, Holm and FZ0 sums, Z2's −0.70 recovered by simulation, FZ0 lowest at the true VaR/ES | Published numbers where they exist, hand sums elsewhere |
| Storage | `gold.forecasts` (one row per method per day, `kind = backtest`) and `gold.backtest_results` in Iceberg; MLflow experiment `phase6-backtest` | The architecture's gold tables |
| Charts | One 7-panel PNG (loss vs VaR 99%, breaches in red) and one breaches-per-year PNG with the yellow and red lines | Results at a glance |
| **t refit day (clarification)** | If the month's first trading day has fewer than 500 days of returns, the refit uses the first day of that month that has them | Only the first forecast (for 2013-01-01) is affected: 2012-12-03 has only 497 daily returns (the first price day has none), so M4 and M6 refit on 2012-12-06, the first December day with 500 |

**Note on the 255-day Kupiec row:** the table prints only "N < 7". Zero breaches in 255 days gives LR = 5.13, which the likelihood-ratio test itself rejects at 5%, so the test checks only the upper limit for that row.

## Amendment (post-hoc): bond holding waits for 500 days of history
The first backtest run stopped at 2018-06-01: from then on the fund held LTGILTBEES, whose prices begin on 2018-05-14, so no method had the 250 or 500 days of returns it needs. Chosen fix (by the user, before any result was seen): a bond holding is bought only at the first rebalance where it has 500 daily returns (`portfolio.MIN_HISTORY`). LTGILTBEES is now bought on 2020-05-01, and CASH holds the weight before that. Gold positions and P&L were rebuilt, the Phase 5 table was rerun (NAV on 2024-12-30 is now ₹481.76 crore, was ₹499.55 crore), and the P&L reconciliation still matches Excel to under ₹1. Recorded as "Amendment (post-hoc)" in [questions.md](../results/questions.md).
