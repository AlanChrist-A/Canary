"""Q2: does a LightGBM volatility forecast beat GARCH(1,1) once plugged into M5? (questions.md §2, ADR 0018)

Both models forecast tomorrow's volatility of the portfolio return (tonight's holdings replayed over history).
M5 then becomes "portfolio FHS": the last 500 days of portfolio P&L, divided by their EWMA volatility as in M5,
are rescaled by the model's forecast instead of by tomorrow's EWMA volatility. Both models plug in the same way.
"""  # what this file does

import datetime as dt  # dates

import numpy as np  # fast maths on arrays
import pandas as pd  # tables with dates
from scipy import stats  # normal distribution for the one-sided p-value

from canary.backtest import stats as bt  # FZ0, Diebold-Mariano, Z2 critical value
from canary.backtest import walk  # the Phase 6 walk-forward engine and scoring
from canary.catalog import get_catalog  # the Iceberg catalog
from canary.config import RESULTS_DIR  # public results folder
from canary.risk.methods import SEED_DAYS, WINDOW, _simulated, _window, ewma_vol_path, refit_day  # M5 parts
from canary.silver import _write  # replace an Iceberg table's contents (new snapshot)

GARCH_DAYS = 1000  # GARCH fits on the last 1,000 days (questions.md §2.2)
TRAIN_START = dt.date(2011, 1, 3)  # LightGBM's expanding window starts here (§2.3)
FLOOR = 1e-6  # |return| floor so log|0| is not minus infinity (ADR 0018)
LGB = {"n_estimators": 200, "learning_rate": 0.05, "num_leaves": 15, "random_state": 42, "verbose": -1,
       "n_jobs": 1}  # frozen settings; one thread is ~20x faster on small data and gives identical trees
ML, BASE = "M5+LGBM", "M5+GARCH"  # the two variants the keep rule compares


def port_returns(as_of: dt.date, positions: pd.Series, history: pd.DataFrame) -> pd.Series:  # one return per day
    w = positions / positions.sum()  # tonight's weights
    return history.loc[:as_of, positions.index].dropna() @ w  # weighted daily return on every complete day


def _asof(s: pd.Series, idx: pd.Index, strict: bool) -> np.ndarray:  # last value on (or strictly before) each day
    pos = pd.DatetimeIndex(s.index).searchsorted(pd.DatetimeIndex(idx), side="left" if strict else "right") - 1  # row
    return np.where(pos >= 0, s.to_numpy()[np.clip(pos, 0, None)], np.nan)  # nothing known yet -> blank


def features(r: pd.Series, us_vix: pd.Series, in_vix: pd.Series) -> pd.DataFrame:  # row d = known at d's close
    f = pd.DataFrame(index=r.index)  # one row per day
    for n in (5, 22, 66):  # realised volatility windows (§2.3)
        f[f"rv{n}"] = np.sqrt((r**2).rolling(n).mean())  # zero-mean, like the risk methods
    f["abs_r"] = r.abs()  # today's absolute return (day T-1 for the forecast of T)
    f["us_vix"] = _asof(us_vix, r.index, strict=True)  # US VIX from the day before (closes after the NSE)
    f["in_vix"] = _asof(in_vix, r.index, strict=False)  # India VIX at today's close
    f["dow"] = (pd.DatetimeIndex(r.index) + pd.offsets.BDay(1)).day_of_week  # weekday of the next business day
    return f  # features


def lgbm_sigma(as_of: dt.date, positions: pd.Series, history: pd.DataFrame, us_vix: pd.Series,
               in_vix: pd.Series) -> float:  # LightGBM forecast of tomorrow's return volatility
    from lightgbm import LGBMRegressor  # imported here so other commands stay fast

    refit = refit_day(as_of, positions, history)  # trained on data up to this month's refit day
    r = port_returns(as_of, positions, history)  # the portfolio's past returns
    f = features(r, us_vix, in_vix)  # what was known each evening
    nxt = r.shift(-1)  # the next day's return (the thing being forecast)
    train = f.loc[TRAIN_START:refit].iloc[:-1]  # rows whose next day is on or before the refit day
    train = train[train["rv66"].notna()]  # need 66 days of history; LightGBM handles other blanks itself
    y = np.log(np.maximum(nxt.loc[train.index].abs(), FLOOR))  # target: log |next return|
    model = LGBMRegressor(**LGB).fit(train, y)  # fixed settings, no tuning
    c = np.sqrt(np.mean(nxt.loc[train.index] ** 2 / np.exp(2 * model.predict(train))))  # calibrate to a sigma
    return float(np.exp(model.predict(f.iloc[[-1]])[0]) * c)  # tonight's row -> tomorrow's sigma


def garch_sigma(as_of: dt.date, positions: pd.Series, history: pd.DataFrame) -> float:  # GARCH(1,1)-t forecast
    from arch import arch_model  # imported here so other commands stay fast

    refit = refit_day(as_of, positions, history)  # refit day (has at least 500 days, ADR 0018)
    r = port_returns(as_of, positions, history) * 100  # in percent: the optimiser is steadier
    spec = {"mean": "Zero", "vol": "GARCH", "p": 1, "q": 1, "dist": "t"}  # GARCH(1,1), Student-t shocks
    params = arch_model(r.loc[:refit].iloc[-GARCH_DAYS:], **spec).fit(disp="off").params  # fit up to the refit day
    res = arch_model(r.iloc[-GARCH_DAYS:], **spec).fix(params)  # run the fitted model up to tonight
    return float(np.sqrt(res.forecast(horizon=1, reindex=False).variance.iloc[-1, 0])) / 100  # back to a fraction


def fhs_port(as_of: dt.date, positions: pd.Series, history: pd.DataFrame, sigma: float, name: str) -> dict:  # M5
    r, v = _window(as_of, positions, history, WINDOW)  # last 500 days, tonight's values
    port = r @ v  # portfolio P&L each day in INR
    path, _ = ewma_vol_path(port)  # its EWMA volatility for each past day
    z = port[SEED_DAYS:] / path  # past moves in "volatility units"
    loss = -z * sigma * v.sum()  # rescaled to the model's forecast (sigma is a return, times the fund value)
    return _simulated(loss[:, None], pd.Index(["portfolio"]), method=name, sigma=sigma)  # VaR, ES


def make_methods(us_vix: pd.Series, in_vix: pd.Series) -> dict:  # the two Q2 variants, same interface as METHODS
    return {BASE: lambda a, p, h: fhs_port(a, p, h, garch_sigma(a, p, h), BASE),  # baseline
            ML: lambda a, p, h: fhs_port(a, p, h, lgbm_sigma(a, p, h, us_vix, in_vix), ML)}  # challenger


def keep_rule(fc: pd.DataFrame, tab: pd.DataFrame) -> dict:  # questions.md §2.4
    s = fc.assign(fz=bt.fz0(fc["loss"].to_numpy(), fc["var_975"].to_numpy(), fc["es_975"].to_numpy()))  # daily scores
    w = s.pivot(index="date", columns="method", values="fz")  # one column per variant
    dm, _ = bt.diebold_mariano((w[ML] - w[BASE]).to_numpy())  # negative = ML scores lower (better)
    p = float(stats.norm.cdf(dm))  # one-sided p-value: is ML's average score lower?
    gate = {"Kupiec": tab["holm_pof"] >= walk.LEVEL, "independence": tab["holm_ind"] >= walk.LEVEL,  # gate tests
            "conditional coverage": tab["holm_cc"] >= walk.LEVEL, "Z2": tab["z2"] >= bt.Z2_CRIT,  # ...
            "no red year": tab["red_years"] == 0}  # §1.5 step 1, test by test
    lost = [k for k, ok in gate.items() if ok[BASE] and not ok[ML]]  # tests GARCH passes but ML fails
    lower = bool(tab.loc[ML, "fz0"] < tab.loc[BASE, "fz0"])  # rule 1, first half
    return {"keep": lower and p < walk.LEVEL and not lost, "lower": lower, "dm": dm, "p": p, "lost": lost}  # verdict


def _series(s: pd.DataFrame, name: str) -> pd.Series:  # one silver series as date -> value
    x = s[s["series"] == name]  # its rows
    return pd.Series(x["value"].to_numpy(), index=pd.to_datetime(x["date"])).sort_index()  # sorted by date


def evaluate(catalog, ns: str = "gold", start: dt.date = walk.START, end: dt.date = walk.END) -> tuple:  # walk + score
    series = catalog.load_table("silver.series").scan().to_pandas()  # yields and VIX
    methods = make_methods(_series(series, "VIXCLS"), _series(series, "^INDIAVIX"))  # US VIX, India VIX
    fc = walk.walk(methods, *walk.inputs(catalog, ns), start, end)  # every day in the window, both variants
    tab, yearly, _ = walk.score(fc)  # Phase 6 tests and gate
    return fc, tab, yearly, keep_rule(fc, tab)  # forecasts, scores, yearly breaches, keep-rule numbers


def write_md(tab: pd.DataFrame, yearly: pd.DataFrame, k: dict, path) -> None:  # the comparison table + decision
    yes = {True: "pass", False: "**fail**"}  # gate label
    lines = [f"# Phase 8: Q2 volatility study ({walk.START} to {walk.END})", "",  # title
             ("Both variants are M5 as portfolio FHS; only tomorrow's volatility differs (ADR 0018). "
             "Rules: [questions.md](questions.md) §2. M5 with its own EWMA scaling is in [backtest_dev.md](backtest_dev.md)."),
             f"Holm over the {3 * len(tab)} coverage tests of these two variants; Z2 fails below {bt.Z2_CRIT}.", "",
             ("| Variant | Days | Breaches (exp.) | Kupiec p (Holm) | Indep. p (Holm) | Cond. cov. p (Holm) "
             "| Yellow / red years | Z2 | FZ0 | Gate |"), "|---|---|---|---|---|---|---|---|---|---|"]  # header
    for n, r in tab.iterrows():  # one row per variant
        lines.append(f"| {n} | {r['days']} | {r['breaches']} ({r['expected']:.1f}) | {r['p_pof']:.3f} "
                     f"({r['holm_pof']:.3f}) | {r['p_ind']:.3f} ({r['holm_ind']:.3f}) | {r['p_cc']:.3f} "
                     f"({r['holm_cc']:.3f}) | {r['yellow_years']} / {r['red_years']} | {r['z2']:.2f} | "
                     f"{r['fz0']:.4f} | {yes[bool(r['gate'])]} |")  # one row
    lines += ["", "## Decision (keep-ML rule, §2.4)", "",  # section
              (f"1. Lower average FZ0 than {BASE}: **{'yes' if k['lower'] else 'no'}**; one-sided Diebold-Mariano "
              f"DM {k['dm']:.2f}, p {k['p']:.3f} (needs < 0.05)."),  # rule 1
              f"2. Fails a gate test that {BASE} passes: **{', '.join(k['lost']) or 'none'}**.", "",  # rule 2
              f"**Verdict: {'keep M5+LGBM' if k['keep'] else 'no gain from ML'}.**", "",  # the answer
              "## Breaches per calendar year", "", "| Year | " + " | ".join(yearly.columns) + " |",  # section
              "|---|" + "---|" * len(yearly.columns)]  # header
    for y, r in yearly.iterrows():  # one row per year
        lines.append(f"| {y} | " + " | ".join(str(v) for v in r) + " |")  # counts
    lines += ["", "Why ML lost (a diagnosis, not a change to the rule): see [ADR 0018](../adr/0018-q2-volatility-study.md).",
              "", "Honesty note: development window only; the locked window (Phase 9) decides the final Q2 answer."]  # notes
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")  # save


def run(catalog=None) -> dict:  # `canary q2`: walk both variants over 2013-2024, score, decide
    catalog = catalog or get_catalog()  # open the catalog
    fc, tab, yearly, k = evaluate(catalog)  # every development day, both variants, the pre-registered decision
    _write(catalog, "gold.q2_forecasts", fc)  # every forecast with its outcome (Q1's table is untouched)
    write_md(tab, yearly, k, RESULTS_DIR / "q2_volatility.md")  # the comparison table + decision note
    return k  # for the command line
