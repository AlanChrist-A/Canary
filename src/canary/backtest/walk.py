"""Walk-forward backtest: for every day T in the window, forecast from the close of T-1, then compare with T's real loss.

Then score each method with the frozen tests and the "gate then score" rule in questions.md §1.5.
"""  # what this file does

import datetime as dt  # dates

import matplotlib  # charts

matplotlib.use("Agg")  # draw to files, no window
import matplotlib.pyplot as plt  # drawing (after use("Agg"))
import pandas as pd  # tables
from scipy import stats as sps  # exact binomial interval

from canary.backtest import stats as bt  # the tests
from canary.catalog import get_catalog  # the Iceberg catalog
from canary.config import assert_before_lock, mlflow_experiment  # locked-window guard, local MLflow store
from canary.risk.run import load  # gold returns + positions
from canary.silver import _write  # replace an Iceberg table's contents (new snapshot)

START, END = dt.date(2013, 1, 1), dt.date(2024, 12, 31)  # development window (questions.md §0)
LEVEL = 0.05  # significance level for every test
CR = 1e7  # 1 crore rupees


def inputs(catalog=None, ns: str = "gold") -> tuple:  # gold (or live) tables -> (returns, units, prices, loss)
    catalog = catalog or get_catalog()  # open the catalog
    returns, positions = load(catalog, ns)  # daily returns, units per rebalance
    p = catalog.load_table(f"{ns}.prices_inr").scan().to_pandas()  # long prices
    prices = p.pivot(index="date", columns="symbol", values="price_inr").sort_index()  # one column per asset
    units = positions.pivot(index="rebalance_date", columns="symbol", values="units").sort_index()  # per rebalance
    pnl = catalog.load_table(f"{ns}.pnl_hypothetical").scan().to_pandas()  # P&L per holding per day
    loss = -pnl.groupby("date")["pnl_inr"].sum().sort_index()  # fund loss per day (positive = lost money)
    return returns, units, prices, loss  # everything the walk needs


def values_at(as_of: dt.date, units: pd.DataFrame, prices: pd.DataFrame) -> pd.Series:  # INR held at as_of close
    u = units.loc[:as_of].iloc[-1].dropna()  # units from the last rebalance on or before as_of
    return (u * prices.loc[as_of, u.index]).rename("value_inr")  # value of each holding


def walk(methods: dict, returns: pd.DataFrame, units: pd.DataFrame, prices: pd.DataFrame, loss: pd.Series,
         start: dt.date = START, end: dt.date = END) -> pd.DataFrame:  # one row per (method, day)
    assert_before_lock(end)  # never score a locked day
    days = returns.index  # the trading calendar
    targets = [d for d in loss.index if start <= d <= end]  # days whose loss we forecast
    rows, year = [], None  # results, progress marker
    for t in targets:  # step forward one day at a time
        as_of = days[days.searchsorted(t) - 1]  # the trading day before t
        known = returns.loc[:as_of]  # only what was known at the close of as_of (no look-ahead)
        pos = values_at(as_of, units, prices)  # what we held that night
        for name, fn in methods.items():  # every method sees the same inputs
            f = fn(as_of, pos, known)  # the sealed forecast for t
            rows.append({"method": name, "as_of": as_of, "date": t, "var_99": f["var_99"], "es_975": f["es_975"],
                         "var_975": f["var_975"], "loss": float(loss[t])})  # forecast + outcome
        if t.year != year:  # first day of a new year
            year = t.year  # remember it
            print(f"  backtest {year} ...", flush=True)  # progress
    return pd.DataFrame(rows)  # long table


def score(fc: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:  # (per-method table, yearly breaches, verdict)
    rows, yearly = [], {}  # results
    for name, g in fc.groupby("method", sort=False):  # one method at a time
        loss, hits = g["loss"].to_numpy(), (g["loss"] > g["var_99"]).to_numpy()  # outcomes, VaR 99% breaches
        x, t = int(hits.sum()), len(hits)  # breaches, days
        lr, p_pof = bt.kupiec(x, t)  # breach count
        ch = bt.christoffersen(hits)  # clustering
        by_year = pd.Series(hits, index=pd.to_datetime(g["date"]).dt.year.to_numpy()).groupby(level=0).sum()  # per year
        yearly[name] = by_year  # for the chart and table
        lo, hi = sps.binomtest(x, t, bt.P).proportion_ci(0.95, method="exact")  # Clopper-Pearson interval
        z = bt.z2(loss, g["var_975"].to_numpy(), g["es_975"].to_numpy())  # ES test
        fz = bt.fz0(loss, g["var_975"].to_numpy(), g["es_975"].to_numpy()).mean()  # average score
        rows.append({"method": name, "days": t, "breaches": x, "expected": t * bt.P, "rate": x / t,
                     "rate_lo": lo, "rate_hi": hi, "lr_pof": lr, "p_pof": p_pof, "p_ind": ch["p_ind"],
                     "p_cc": ch["p_cc"], "yellow_years": int((by_year.between(5, 9)).sum()),
                     "red_years": int((by_year >= 10).sum()), "z2": z, "fz0": fz})  # one row
    tab = pd.DataFrame(rows).set_index("method")  # per-method table
    adj = bt.holm(tab[["p_pof", "p_ind", "p_cc"]].to_numpy().ravel()).reshape(-1, 3)  # Holm over all 21 tests
    tab[["holm_pof", "holm_ind", "holm_cc"]] = adj  # adjusted p-values
    tab["gate"] = ((adj >= LEVEL).all(axis=1) & (tab["z2"] >= bt.Z2_CRIT) & (tab["red_years"] == 0))  # §1.5 step 1
    verdict = _verdict(fc, tab)  # §1.5 steps 2-4
    return tab, pd.DataFrame(yearly).fillna(0).astype(int), verdict  # results


def failed(r: pd.Series) -> list[str]:  # which gate tests one method fails (questions.md §1.5)
    tests = {"Kupiec": r["holm_pof"] >= LEVEL, "independence": r["holm_ind"] >= LEVEL,  # coverage tests
             "conditional coverage": r["holm_cc"] >= LEVEL, "Z2": r["z2"] >= bt.Z2_CRIT,  # ...
             "no red year": r["red_years"] == 0}  # traffic light
    return [k for k, ok in tests.items() if not ok]  # the ones that failed


def _verdict(fc: pd.DataFrame, tab: pd.DataFrame) -> dict:  # winner + Diebold-Mariano against other passers
    passers = tab[tab["gate"]].sort_values("fz0")  # methods that passed, best score first
    if passers.empty:  # rule 4: nobody passed
        return {"winner": None, "best_failing": tab["fz0"].idxmin(), "dm": pd.DataFrame()}  # best of a failing set
    win = passers.index[0]  # rule 2: lowest average FZ0
    s = fc.assign(fz=bt.fz0(fc["loss"].to_numpy(), fc["var_975"].to_numpy(), fc["es_975"].to_numpy()))  # daily scores
    w = s.pivot(index="date", columns="method", values="fz")  # one column per method
    dm = [{"vs": o, **dict(zip(("dm", "p"), bt.diebold_mariano((w[win] - w[o]).to_numpy())))}  # winner minus other
          for o in passers.index[1:]]  # every other passer
    dm = pd.DataFrame(dm, columns=["vs", "dm", "p"])  # table (may be empty)
    if len(dm):  # Holm over the DM family
        dm["holm"] = bt.holm(dm["p"])  # adjusted p-values
    return {"winner": win, "best_failing": None, "dm": dm}  # rule 3 is read from dm


def save(fc: pd.DataFrame, tab: pd.DataFrame, catalog=None) -> None:  # Iceberg gold tables + MLflow
    catalog = catalog or get_catalog()  # open the catalog
    _write(catalog, "gold.forecasts", fc.assign(kind="backtest"))  # every sealed forecast with its outcome
    _write(catalog, "gold.backtest_results", tab.reset_index().assign(start=START, end=END))  # per-method scores
    mlflow = mlflow_experiment("phase6-backtest")  # local MLflow store
    for name, r in tab.iterrows():  # one MLflow run per method
        with mlflow.start_run(run_name=f"{name} {START}..{END}"):  # settings + scores
            # which method, which dates, and whether it passed
            mlflow.log_params({"method": name, "start": str(START), "end": str(END), "gate": bool(r["gate"])})
            # its scores
            mlflow.log_metrics({k: float(r[k]) for k in ("breaches", "p_pof", "p_ind", "p_cc", "z2", "fz0")})


def charts(fc: pd.DataFrame, yearly: pd.DataFrame, out_breach, out_year) -> None:  # the two PNGs
    names = list(dict.fromkeys(fc["method"]))  # methods in their run order
    fig, axes = plt.subplots(len(names), 1, figsize=(11, 2.1 * len(names)), sharex=True)  # one panel each
    for ax, name in zip(axes, names):  # one method per panel
        g = fc[fc["method"] == name]  # its rows
        d = pd.to_datetime(g["date"])  # x axis
        hit = g["loss"] > g["var_99"]  # breaches
        ax.plot(d, g["loss"] / CR, lw=0.4, c="grey", label="real loss")  # what happened
        ax.plot(d, g["var_99"] / CR, lw=0.8, c="tab:blue", label="VaR 99%")  # what we forecast
        ax.scatter(d[hit], g["loss"][hit] / CR, s=8, c="red", zorder=3, label="breach")  # loss beyond VaR
        ax.set_ylabel(f"{name}\n₹ cr")  # panel label
        ax.set_title(f"{name}: {int(hit.sum())} breaches in {len(g)} days", fontsize=9, loc="left")  # count
    axes[0].legend(loc="upper left", fontsize=8, ncol=3)  # key once
    fig.tight_layout()  # no clipped labels
    fig.savefig(out_breach, dpi=110)  # save
    plt.close(fig)  # free memory
    fig, ax = plt.subplots(figsize=(11, 4))  # breaches per year
    yearly.plot.bar(ax=ax, width=0.85)  # grouped bars: years x methods
    ax.axhline(4.5, ls="--", c="gold", label="yellow from 5")  # Basel yellow zone
    ax.axhline(9.5, ls="--", c="red", label="red from 10")  # Basel red zone
    ax.set_ylabel("VaR 99% breaches")  # y label
    ax.set_title("Breaches per calendar year (about 2.5 expected)")  # title
    ax.legend(ncol=5, fontsize=8)  # key
    fig.tight_layout()  # no clipped labels
    fig.savefig(out_year, dpi=110)  # save
    plt.close(fig)  # free memory


def table(tab: pd.DataFrame) -> list[str]:  # one markdown row per method
    yes = {True: "pass", False: "**fail**"}  # gate label
    out = [("| Method | Days | Breaches (exp.) | Rate, exact 95% CI | Kupiec p (Holm) | Indep. p (Holm) "
            "| Cond. cov. p (Holm) | Yellow / red years | Z2 | FZ0 | Gate |"), "|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, r in tab.iterrows():  # one row per method
        out.append(f"| {k} | {r['days']} | {r['breaches']} ({r['expected']:.1f}) | {r['rate']:.2%} "
                   f"[{r['rate_lo']:.2%}, {r['rate_hi']:.2%}] | {r['p_pof']:.3f} ({r['holm_pof']:.3f}) | "
                   f"{r['p_ind']:.3f} ({r['holm_ind']:.3f}) | {r['p_cc']:.3f} ({r['holm_cc']:.3f}) | "
                   f"{r['yellow_years']} / {r['red_years']} | {r['z2']:.2f} | {r['fz0']:.4f} | {yes[bool(r['gate'])]} |")
    return out  # header + rows


def write_md(tab: pd.DataFrame, yearly: pd.DataFrame, verdict: dict, path) -> None:  # the Q1 development results
    lines = [f"# Phase 6: Q1 development backtest ({START} to {END})", "",  # title
             "Each day's forecast uses only data up to the close of the day before. Breach = loss > VaR 99%.",
             f"Tests at 5%, Holm-adjusted over all {3 * len(tab)} coverage tests; Z2 fails below {bt.Z2_CRIT}.",
             ("Rules: [questions.md](questions.md) §1.5. Charts: [backtest_breaches.png](backtest_breaches.png), "
              "[backtest_yearly.png](backtest_yearly.png)."), ""] + table(tab)  # links + the per-method table
    lines += ["", "## Verdict", ""]  # section
    if verdict["winner"] is None:  # rule 4
        lines.append(f"No method passed the gate. Best of a failing set by FZ0: **{verdict['best_failing']}**.")
    else:  # rules 2-3
        lines.append(f"Development winner (lowest FZ0 among passers): **{verdict['winner']}**.")  # rule 2
        for _, r in verdict["dm"].iterrows():  # rule 3
            real = "significantly better than" if r["holm"] < LEVEL else "not significantly better than"  # wording
            lines.append(f"- {real} {r['vs']} (DM {r['dm']:.2f}, p {r['p']:.3f}, Holm {r['holm']:.3f})")  # one line
    lines += ["", "## Breaches per calendar year (green 0-4, yellow 5-9, red 10+)", "",  # section
              "| Year | " + " | ".join(yearly.columns) + " |", "|---|" + "---|" * len(yearly.columns)]  # header
    for y, r in yearly.iterrows():  # one row per year
        lines.append(f"| {y} | " + " | ".join(str(v) + ("" if v < 5 else " Y" if v < 10 else " R") for v in r) + " |")
    lines += ["", ("Honesty note: one year at 99% gives about 2.5 expected breaches, so single years prove little; "
                   "these results hold only for this fund and these dates.")]  # §4
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")  # save
