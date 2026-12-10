# ADR 0017: Daily live run (Phase 7)

**Date:** 2026-12-10 · **Status:** Accepted. Each choice below was made by the user by question card.

| Item | Choice | Why |
|---|---|---|
| Locked-window data | Locked days are **model inputs only**. The live run never makes or scores a forecast for a locked day and never stores or publishes locked-day P&L (`live.pnl_hypothetical` starts 2026-12-01). `config.assert_outside_lock` enforces it; the backtest keeps its stricter `assert_before_lock` | A December 2026 forecast needs the last 500 days, all of them locked. Scoring the locked window still waits for Phase 9 |
| Where it runs | On the laptop for now: Windows Task Scheduler task "Canary daily", 07:00 IST Tue-Sat (also runs a missed time once the laptop is on), running `scripts/daily.ps1`. `.github/workflows/daily.yml` is ready but skipped until the repository variable `CANARY_ACTIONS` is `on` | The Iceberg catalog is on the laptop until R2 is set up (ADR 0004). Keeping raw Yahoo prices out of the public Actions cache respects ADR 0005 |
| Live tables | `portfolio.run(through=T)` writes `live.prices_inr`, `live.positions`, `live.pnl_hypothetical`, `live.ust10y`. The `gold.*` development tables are untouched | Same fund, same rules, continued from 2011; the Phase 6 numbers cannot change |
| Sealed forecast | `docs/results/live/forecasts/<as_of>.json`: all 7 frozen variants for the next trading day after `as_of`, made exactly as in the backtest. A file is never rewritten | The git commit time proves it existed before the outcome. Named by `as_of` because the next trading day is only certain afterwards |
| US 10-year yield | Treasury's `current.json` (10 Yr par yield) fills only days FRED has not published yet; FRED wins wherever both exist | FRED's DGS10 is about one day late, so it misses a 07:00 IST run. It is the same CMT rate |
| Late source | For day T: every instrument whose exchange traded (exchange_calendars XBOM / XNYS), both ECB rates on TARGET days, DGS10 on US bond-market days | A holiday must not look like a late source |
| Holiday years not yet in the package | A weekday is assumed open; a real holiday then shows as a late-source issue | exchange_calendars records XBOM holidays only to 2026 today: update the package when it adds 2027 |
| Retries | 3 retries per download (30 s, 2 min, 5 min). If any problem remains: open an issue and seal **no** forecast | A missing forecast is honest; a wrong one is not |
| Alerts | A GitHub issue with label `canary-alert` (GitHub emails the owner) for: a failed run, a VaR 99% breach, an ECB vs Yahoo mismatch on T, a missed day. One open issue per title, so reruns add nothing. Local runs use `GH_TOKEN` from `.env` (a fine-grained token with Issues read/write on this repo only); without it alerts go to `.local/alerts.log` | Problems must reach you, and a rerun must change nothing |
| Schedule self-check | Each run checks that the previous trading day has a sealed forecast; if not, it opens a "No forecast was sealed" issue | Covers a laptop that was off, a failed run, or GitHub turning the schedule off |
| t refit | The daily run computes the Student-t setting exactly as the backtest did (refit on the month's first trading day, current holdings). The monthly `retrain` job only records it (`live/t_df.json`, MLflow) | The live method must be the tested method |
| Weekly job | `weekly_backtest` scores the live track record so far (`docs/results/live_record.md`) | The 2013-2024 development backtest never changes |
| Published NAV | Each sealed file shows the fund value at `as_of`, so the total locked-window return is visible; no daily locked P&L, forecast or breach is | VaR in rupees needs the holdings' value |
