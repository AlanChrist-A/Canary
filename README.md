# Canary

**An early-warning risk engine for a paper ₹100 crore fund that holds Indian and US assets.**

Every morning, Canary forecasts how much the fund could lose on its next trading day (99% VaR and 97.5% Expected Shortfall). It commits each forecast publicly before the result is known, and it tests which risk method works on years the methods never saw.

> **Status:** Phase 9 done: the locked window (2025-01 to 2026-11) was opened once ([log](docs/results/locked_log.md)); the development winner M4 still passes every test (6 breaches in 497 days, 5.0 expected), and LightGBM still adds nothing ([final verdict](docs/results/locked_verdict.md)). Phase 8 done: on 2013-2024, a LightGBM volatility forecast does **not** beat GARCH(1,1) inside M5 (156 breaches vs 32; [results](docs/results/q2_volatility.md)), so the pre-registered answer is "no gain from ML". Phase 7 built: a daily live run seals a forecast from all 7 methods before the outcome exists ([latest](docs/results/live/latest.json), [track record](docs/results/live_record.md)); it runs on the laptop until the R2 catalog is ready. Phase 6 done: walk-forward backtest over 2013-2024; only M4 and M6 (EWMA + Student-t) pass the gate, and M4 wins by score but is not significantly better than M6 ([results](docs/results/backtest_dev.md)). Phase 5 done: risk methods M1-M6 run on one day ([table](docs/results/risk_one_day.md), [M6 convergence](docs/results/m6_convergence.png)). Phase 4 done: the questions, tests and pass rules are [pre-registered](docs/results/questions.md) before any backtest result. Phase 3 (portfolio and daily hypothetical P&L in INR) done. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md) and the [kill-shot result](docs/results/killshot.md).

**Try it:** `uv sync`, then `uv run canary killshot` (also `ingest all`, `bronze-report`, `silver`, `gold`, `reconcile`, `probe-sources`, `iceberg-check`, `version`). Tests: `uv run pytest`.

**Stack (planned):** Python 3.12 · uv · Apache Iceberg on Cloudflare R2 · DuckDB · Great Expectations · Apache Airflow (Docker) · GitHub Actions · PySpark · LightGBM · GARCH · MLflow · Streamlit

**Disclaimer:** this is an educational project. It uses a paper portfolio and gives no investment advice. Raw market data is not redistributed.

Licence: MIT · Author: AlanChrist-A
