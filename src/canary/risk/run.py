"""Run all 7 method variants on one day from the gold tables, log to MLflow, write the table and the M6 chart."""

import datetime as dt  # dates
import os  # environment settings

import matplotlib  # charts

matplotlib.use("Agg")  # draw to files, no window
import matplotlib.pyplot as plt  # drawing (after use("Agg"))
import numpy as np  # arrays
import pandas as pd  # tables

from canary.catalog import get_catalog  # the Iceberg catalog
from canary.config import LOCAL_DIR  # local tool state folder
from canary.risk import methods as m  # M1-M6

SIZES = [1_000, 2_000, 5_000, 10_000, 20_000, 50_000, 100_000, 200_000, 500_000, 1_000_000]  # M6 scenario counts
SEEDS = range(42, 62)  # 20 seeds per size show the spread


def load(catalog=None, ns: str = "gold") -> tuple[pd.DataFrame, pd.DataFrame]:  # gold (or live) -> (returns, positions)
    catalog = catalog or get_catalog()  # open the catalog
    prices = catalog.load_table(f"{ns}.prices_inr").scan().to_pandas()  # date, symbol, price_inr
    wide = prices.pivot(index="date", columns="symbol", values="price_inr").sort_index()  # one column per asset
    returns = wide.pct_change(fill_method=None)  # simple returns (P_T / P_T-1 - 1)
    positions = catalog.load_table(f"{ns}.positions").scan().to_pandas()  # units per rebalance
    return returns, positions  # what every method needs


def holdings(as_of: dt.date, positions: pd.DataFrame, catalog=None) -> pd.Series:  # INR value held at as_of close
    catalog = catalog or get_catalog()  # open the catalog
    last = positions[positions["rebalance_date"] <= as_of]  # rebalances known at as_of
    units = last[last["rebalance_date"] == last["rebalance_date"].max()].set_index("symbol")["units"]  # current units
    prices = catalog.load_table("gold.prices_inr").scan().to_pandas()  # prices
    p = prices[prices["date"] == as_of].set_index("symbol")["price_inr"]  # that day's close
    return (units * p[units.index]).rename("value_inr")  # value of each holding


def run_day(as_of: dt.date, out_md, catalog=None) -> pd.DataFrame:  # all variants on one day
    import mlflow  # imported here so other commands stay fast

    catalog = catalog or get_catalog()  # open once
    returns, positions = load(catalog)  # inputs
    pos = holdings(as_of, positions, catalog)  # what we hold tonight
    os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")  # quiet MLflow
    mlflow.set_tracking_uri(f"sqlite:///{(LOCAL_DIR / 'mlflow.db').as_posix()}")  # local store (git-ignored)
    mlflow.set_experiment("phase5-risk")  # one experiment for these runs
    rows, comps = [], {}  # summary rows, component VaRs
    for name, fn in m.METHODS.items():  # every frozen variant
        f = fn(as_of, pos, returns)  # the forecast
        d = {k: v for k, v in f["details"].items() if k != "component_var_99"}  # small settings only
        with mlflow.start_run(run_name=f"{name} {as_of}"):  # one MLflow run per method
            mlflow.log_params({"method": name, "as_of": str(as_of), **d})  # settings
            mlflow.log_metrics({k: f[k] for k in ("var_99", "es_975", "var_975")})  # numbers
        rows.append({"method": name, "setting": d["method"], "var_99": f["var_99"], "es_975": f["es_975"],  # row
                     "var_975": f["var_975"], "df": d.get("df")})  # one table row
        comps[name] = f["details"]["component_var_99"]  # per-holding split
    table = pd.DataFrame(rows).set_index("method")  # summary
    write_md(as_of, pos, table, pd.DataFrame(comps), out_md)  # save the report
    return table  # also shown in the terminal


def write_md(as_of, pos: pd.Series, table: pd.DataFrame, comps: pd.DataFrame, path) -> None:  # results only
    nav = pos.sum()  # fund value
    cr = 1e7  # 1 crore rupees
    lines = [f"# Phase 5: all methods on one day (forecast for the trading day after {as_of})", "",  # title
             f"Holdings valued at the close of {as_of}: NAV ₹{nav / cr:,.2f} crore. Numbers are 1-day losses.", "",
             "| Method | Setting | VaR 99% (₹ cr) | ES 97.5% (₹ cr) | VaR 97.5% (₹ cr) | VaR 99% (% NAV) | t df |",
             "|---|---|---|---|---|---|---|"]  # header
    for k, r in table.iterrows():  # one row per method
        df = "" if pd.isna(r["df"]) else f"{r['df']:.1f}"  # only M4/M6 have a df
        lines.append(f"| {k} | {r['setting']} | {r['var_99'] / cr:.2f} | {r['es_975'] / cr:.2f} | "  # row
                     f"{r['var_975'] / cr:.2f} | {100 * r['var_99'] / nav:.2f}% | {df} |")  # numbers
    lines += ["", "## Component VaR 99% (₹ cr; each column adds up to that method's VaR)", "",  # section
              "| Holding | " + " | ".join(comps.columns) + " |", "|---|" + "---|" * len(comps.columns)]  # header
    for s, r in comps.iterrows():  # one row per holding
        lines.append(f"| {s} | " + " | ".join(f"{x / cr:.2f}" for x in r) + " |")  # its share in each method
    lines += ["", "Settings: [questions.md](questions.md). Conventions: [ADR 0015](../adr/0015-risk-conventions.md).",
              "M6 convergence: [m6_convergence.png](m6_convergence.png)."]  # links
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")  # save


def convergence(as_of: dt.date, out_png, catalog=None) -> pd.DataFrame:  # M6 VaR vs scenario count
    catalog = catalog or get_catalog()  # open once
    returns, positions = load(catalog)  # inputs
    pos = holdings(as_of, positions, catalog)  # tonight's holdings
    nu, _ = m._refit_df(as_of, pos, returns)  # the M4/M6 df
    r, v = m._window(as_of, pos, returns, m.WINDOW)  # last 500 days
    cov = m.ewma_cov(r)  # EWMA covariance
    exact = m.t_var_es(float(np.sqrt(v @ cov @ v)), nu)[0]  # closed-form t VaR (M4), the target
    res = []  # one row per (size, seed)
    for n in SIZES:  # each scenario count
        for s in SEEDS:  # each seed
            loss = -(m.simulate(cov, nu, n, s) @ v)  # portfolio losses
            res.append({"n": n, "seed": s, "var_99": np.quantile(loss, 0.99)})  # its VaR
    df = pd.DataFrame(res)  # all results
    g = df.groupby("n")["var_99"]  # per size
    lo, mid, hi = g.quantile(0.05) / 1e7, g.median() / 1e7, g.quantile(0.95) / 1e7  # spread in crore
    seed42 = df[df["seed"] == 42].set_index("n")["var_99"] / 1e7  # the frozen seed
    fig, ax = plt.subplots(figsize=(8, 4.5))  # one chart
    ax.fill_between(lo.index, lo, hi, alpha=0.25, label="5-95% across 20 seeds")  # spread band
    ax.plot(mid.index, mid, label="median of 20 seeds")  # middle
    ax.plot(seed42.index, seed42, "o-", ms=3, label="seed 42 (frozen)")  # what M6 uses
    ax.axhline(exact / 1e7, ls="--", c="k", label="closed form (M4, same σ and df)")  # target line
    ax.axvline(m.MC_SCENARIOS, ls=":", c="grey")  # frozen 100k
    ax.set_xscale("log")  # sizes span 1k..1M
    ax.set_xlabel("scenarios")  # x label
    ax.set_ylabel("VaR 99% (₹ crore)")  # y label
    ax.set_title(f"M6 Monte Carlo convergence, as of {as_of}")  # title
    ax.legend()  # key
    fig.tight_layout()  # no clipped labels
    fig.savefig(out_png, dpi=120)  # save
    plt.close(fig)  # free memory
    return df  # raw results for the terminal
