# ADR 0018: Q2 volatility study (Phase 8)

**Date:** 2026-12-10 · **Status:** Accepted. The first four choices were made by the user by question card; the rest fill gaps that questions.md §2 left open.

| Item | Choice | Why |
|---|---|---|
| How a volatility plugs into M5 | **Portfolio FHS:** the last 500 days of portfolio P&L at tonight's holdings, divided by their EWMA volatility path (as M5 does), then rescaled by the model's forecast of tomorrow's volatility instead of by tomorrow's EWMA volatility | Q2 forecasts the volatility of the portfolio, but M5 works asset by asset. Both models plug in the same way, and the past filter uses only earlier days, so nothing leaks |
| Return series the models learn from | Tonight's holdings replayed over every complete past day (weights = holdings ÷ their total) | The models learn the portfolio they forecast, as M4's t refit already does |
| GARCH history | Up to the last 1,000 days before the refit day, and at least 500 (the refit-day rule already guarantees 500) | The data starts in 2011, so early 2013 has only about 500 days. Recorded as a post-hoc amendment in questions.md |
| log\|return\| to a volatility | sigma = exp(prediction) × c, with c chosen so the training rows' squared returns ÷ exp(2 × prediction) average 1. \|return\| is floored at 0.000001 before the log | exp(E[log\|r\|]) is not a standard deviation; calibrating on training data uses no future data |
| Refit | Both models use the data up to the month's refit day (same rule as M4 and M6, ADR 0016) with tonight's holdings, so the fit is redone each day but sees no newer data | The monthly rule, applied exactly as the tested M4 applies it |
| GARCH settings | Zero mean, GARCH(1,1), Student-t shocks, fitted in percent by the `arch` package; then run with the fitted settings up to tonight for a one-day forecast | Percent units keep the optimiser steady |
| LightGBM features | Realised volatility over 5, 22 and 66 days (zero mean), \|return\| tonight, US VIX from the day before tonight, India VIX tonight, weekday of the next business day | §2.3. The next business day ignores holidays, so training and forecasting use the same rule |
| LightGBM threads | `n_jobs=1` | About 20 times faster on ~3,000 rows on this laptop; the trees are identical (no random sampling is used) |
| Scoring | The Phase 6 engine, tests and gate, applied to these two variants only (Holm over their 6 coverage tests). Results in `gold.q2_forecasts`; Q1's `gold.forecasts` is untouched | Same tests as Q1 |
| Keep-ML rule | §2.4: lower average FZ0 with a one-sided Diebold-Mariano p < 0.05, and no gate test (Holm Kupiec, independence, conditional coverage, Z2, no red year) that M5+GARCH passes but M5+LGBM fails | As pre-registered |

## Result (2013-2024) and diagnosis
- **Verdict: no gain from ML.** M5+LGBM has 156 breaches (31.1 expected), 8 red years, Z2 −3.28 and a worse FZ0 (18.68 vs 17.25; one-sided DM p = 1.000). See [q2_volatility.md](../results/q2_volatility.md).
- **M5+GARCH also fails the gate**, on independence and conditional coverage (breaches cluster), while its breach count (32) and Z2 (0.00) are right.
- **Why LightGBM's VaR is too low:** its median VaR is 0.60-0.90 of GARCH's in every year. The calibration factor c is measured on the training rows, where the trees fit closely, so it is too small. Example: trained to 2015, c = 1.56 on the training rows, but 2016 needed 2.33. Tree models also cannot forecast beyond the largest volatility they were trained on (on 2020-03-19, GARCH forecast 2.2% and LightGBM 0.4%).
- **Not changed:** an out-of-fold calibration might fix the level, but trying it now would be tuning after seeing the result. It is noted for the locked-window report and is not used.
