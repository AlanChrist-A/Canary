# ADR 0015: Risk method conventions (Phase 5)

**Date:** 2026-12-10 · **Status:** Accepted. Chosen by the user before any backtest. It adds details that [questions.md](../results/questions.md) leaves open and changes nothing in it.

| Item | Choice | Why |
|---|---|---|
| Returns | Simple returns, P_T / P_T−1 − 1, per holding in INR | Value × return equals the hypothetical P&L exactly, so forecast and realised loss use the same maths |
| Holdings | INR value of each holding at the close of the as-of day | The positions of that day, as in the P&L |
| Quantiles (M1, M5, M6) | NumPy's linear-interpolated quantile of the losses; ES 97.5% = mean of losses at or beyond VaR 97.5% | Smooth from day to day |
| Mean (M2-M4) | Zero | RiskMetrics convention; avoids rewarding past winners with lower VaR |
| EWMA start | Zero-mean covariance of the window's first 30 days, then the λ = 0.94 recursion over the other 470 | The seed weight is about 0.94^470 ≈ 0 |
| FHS scenarios | 470 filtered shocks (the 30 seed days have no earlier volatility forecast) | Follows from the EWMA start |
| Student-t (M4, M6) | Fit ν on the last 500 portfolio returns divided by their EWMA volatility; use the unit-variance t, so VaR = σ · √((ν−2)/ν) · t_ν quantile | σ keeps its meaning as the EWMA volatility |
| ν refit day | First trading day of the as-of month; 500 days ending that day; today's holdings | Monthly refit as frozen |
| Component VaR | M2-M4: exact Euler split. M1, M5, M6: each holding's average loss in the scenarios nearest the VaR 99% cut-off (at least 5, or 0.5% of scenarios), rescaled to add up to VaR | Parametric split is exact; the scenario split is the standard estimate |
| Lock guard | A forecast whose target day (as-of + 1 day) is in the locked window is refused | Forecasting 2025-01-01 counts as using the lock |
| Tracking | Each run logs settings and VaR/ES to MLflow in `.local/mlflow.db` (git-ignored) | ADR 0009 |

**Demo day:** forecast for 2024-12-31 from the close of 2024-12-30, the last development day ([risk_one_day.md](../results/risk_one_day.md)).
