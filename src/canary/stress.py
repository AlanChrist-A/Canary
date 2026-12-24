"""Phase 11: replay past crises on tonight's portfolio, and price hypothetical shocks (ADR 0021)."""  # what this file does

import datetime as dt  # dates
import json  # sealed forecast and stress.json

import matplotlib  # charts

matplotlib.use("Agg")  # draw to files, no window
import matplotlib.pyplot as plt  # drawing (after use("Agg"))
import numpy as np  # arrays
import pandas as pd  # tables

from canary import bond, bronze, shock, sources  # bond maths, FRED download, what-if P&L, cached downloads
from canary.backtest.walk import inputs, values_at  # returns, units, prices, loss; INR held on a day
from canary.catalog import get_catalog  # the Iceberg catalog
from canary.config import RESULTS_DIR, universe  # results folder, fund settings

CRISES = {  # name -> (first close, last close), fixed in ADR 0021
    "Lehman 2008": (dt.date(2008, 9, 12), dt.date(2008, 11, 20)),
    "Taper tantrum 2013": (dt.date(2013, 5, 21), dt.date(2013, 8, 28)),
    "Demonetisation 2016": (dt.date(2016, 11, 8), dt.date(2016, 12, 26)),
    "Covid crash 2020": (dt.date(2020, 2, 19), dt.date(2020, 3, 23)),
    "Rate shock 2022": (dt.date(2022, 1, 3), dt.date(2022, 10, 14)),
}
METHOD = "M4"  # development winner
BETA_DAYS = 500  # same window as the risk methods
CR = 1e7  # 1 crore rupees
INDIA_BOND = ("LTGILTBEES.NS", "GSEC_INDEX", "CASH")  # what can hold the India bond weight
OUT_MD, OUT_JSON, OUT_PNG = (RESULTS_DIR / f for f in ("crisis_replay.md", "stress.json", "crisis_replay.png"))


def prices_2008() -> pd.DataFrame:  # INR prices for autumn 2008, one column per holding (cached, never in bronze)
    start, end = "2008-08-01", "2008-12-31"  # a little before and after the window

    def fred(series: str) -> pd.Series:  # one FRED series, saved in data/cache/
        def fetch() -> pd.Series:  # used only the first time
            df = bronze.parse_fred(bronze.fetch_fred(series, start, end), series)  # date, value
            return pd.Series(df["value"].to_numpy(), index=pd.to_datetime(df["date"])).dropna()  # by date
        return sources._cached(f"fred_{series}_{start}_{end}", fetch)  # download once

    fx, y = fred("DEXINUS"), fred("DGS10")  # rupees per dollar, US 10-year yield
    cur = {s: c for s, c in universe()["instruments"].items() if s != "LTGILTBEES.NS"}  # the ETF did not exist
    raw = {s: sources.yahoo_close("^NSEI" if s == "NIFTYBEES.NS" else s, start, end) for s in cur}  # index for the ETF
    wide = pd.DataFrame(raw).join(fx.rename("fx"), how="outer").join(y.rename("y"), how="outer").sort_index().ffill()
    wide = wide.dropna()  # days on which everything has started
    wide["UST10Y"] = bond.total_return_index(wide["y"]) * wide["fx"]  # Treasury index in INR
    for s in [s for s, c in cur.items() if c == "USD"]:  # US stocks
        wide[s] *= wide["fx"]  # to INR
    wide.index = wide.index.date  # plain dates, like the gold tables
    return wide.drop(columns=["fx", "y"])  # holdings only


def replay(values: pd.Series, prices: pd.DataFrame, start: dt.date, end: dt.date) -> dict:  # one crisis
    """values: INR held tonight. prices: INR prices around the crisis; a holding with none is assumed not to move."""
    p = prices.reindex(columns=values.index).loc[:end]  # prices of what we hold
    p = p.iloc[max(p.index.searchsorted(start, side="right") - 1, 0):]  # from the last close on or before `start`
    still = list(p.columns[p.iloc[0].isna()])  # holdings with no price back then
    p = p.drop(columns=still)  # they contribute no move
    if p.isna().any().any() or len(p) < 2:  # a gap is a data bug, never silently zero
        raise ValueError(f"missing prices between {start} and {end}")  # stop
    v = values[p.columns]  # INR in the holdings that moved
    daily = -(p.pct_change().iloc[1:] @ v)  # loss per day on tonight's values
    path = (p / p.iloc[0] - 1) @ v  # P&L since the first close, holdings kept
    return {"daily": daily, "path": path, "still": still}  # results


def betas(prices: pd.DataFrame, values: pd.Series, currency: dict) -> dict:  # value-weighted beta per market
    r = prices.pct_change(fill_method=None).iloc[-BETA_DAYS:]  # local-currency returns
    out = {}  # market -> (INR value, beta)
    for cur, index in (("INR", "NIFTYBEES.NS"), ("USD", "SPY")):  # each market and its index ETF
        syms = [s for s in values.index if currency.get(s) == cur and s not in INDIA_BOND]  # its stocks
        b = {s: r[s].cov(r[index]) / r[index].var() for s in syms}  # slope of the stock on the index
        total = values[syms].sum()  # INR in that market's stocks
        out[cur] = (float(total), float(sum(values[s] * b[s] for s in syms) / total))  # weighted average
    return out  # both markets


def run(catalog=None) -> dict:  # `canary stress`: crisis table, shocks, chart, stress.json
    catalog = catalog or get_catalog()  # open the catalog
    sealed = json.loads((RESULTS_DIR / "live" / "latest.json").read_text(encoding="utf-8"))["forecast"]  # newest forecast
    as_of, var, es = dt.date.fromisoformat(sealed["as_of"]), *(sealed["methods"][METHOD][k] for k in ("var_99", "es_975"))
    _, units, live, _ = inputs(catalog, "live")  # live tables
    values = values_at(as_of, units, live)  # INR held tonight
    gold = catalog.load_table("gold.prices_inr").scan().to_pandas()  # development prices, 2011-2024
    gold = gold.pivot(index="date", columns="symbol", values="price_inr").sort_index()  # one column per holding
    old = catalog.load_table("gold.forecasts").scan().to_pandas()  # backtest forecasts
    old = old[(old["method"] == METHOD) & (old["loss"] > old["var_99"])]["date"]  # M4's breach days
    rows, paths = [], {}  # table rows, chart lines
    for name, (a, b) in CRISES.items():  # each crisis
        r = replay(values, prices_2008() if a.year < 2011 else gold, a, b)  # tonight's fund in that crisis
        d, path = r["daily"], r["path"]  # daily losses, running P&L
        rows.append({"crisis": name, "from": str(a), "to": str(b), "days": len(d), "worst_day": str(d.idxmax()),
                     "worst_day_loss": float(d.max()), "days_over_var": int((d > var).sum()), "end_loss": float(-path.iloc[-1]),
                     "worst_loss": float(-path.min()), "worst_on": str(path.idxmin()),
                     "breaches_then": int(((old > a) & (old <= b)).sum()) if a.year >= 2013 else None, "no_data": r["still"],
                     "path_pct": (100 * path / values.sum()).round(2).tolist()})
        paths[name] = path  # for the chart
    silver = catalog.load_table("silver.prices").scan().to_pandas()  # local-currency prices
    local = silver[silver["date"] <= as_of].pivot(index="date", columns="symbol", values="adj_close").sort_index()
    mk = betas(local, values, universe()["instruments"])  # stock values and betas
    y = catalog.load_table("live.ust10y").scan().to_pandas().set_index("date")["dgs10"].sort_index().loc[:as_of].iloc[-1]
    sens = {"india_eq_inr": mk["INR"][0], "india_beta": mk["INR"][1], "us_eq_inr": mk["USD"][0], "us_beta": mk["USD"][1],
            "ust_inr": float(values.get("UST10Y", 0.0)), "ust_duration": float(bond.modified_duration(y, y, bond.YEARS)),
            "ust_convexity": float(bond.convexity(y, y, bond.YEARS)),
            "gsec_inr": float(sum(values.get(s, 0.0) for s in INDIA_BOND))}  # all the dashboard needs
    if not np.isclose(sum(v for k, v in sens.items() if k.endswith("_inr")), values.sum()):  # every rupee in one block
        raise ValueError("a holding belongs to no stress block")  # stop
    shocks = {n: shock.pnl(sens, **m) for n, m in shock.SCENARIOS.items()}  # what-if results
    out = {"as_of": str(as_of), "nav_inr": float(values.sum()), "method": METHOD, "var_99": var, "es_975": es,
           "crises": rows, "sensitivities": sens, "shocks": shocks}  # everything public
    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")  # for the dashboard
    chart(paths, out["nav_inr"])  # the picture
    write_md(out)  # the report
    return out  # for the command line


def chart(paths: dict, nav: float) -> None:  # running P&L of each crisis, in % of the fund
    fig, ax = plt.subplots(figsize=(9, 4.5))  # one chart
    for name, p in paths.items():  # one line per crisis
        ax.plot(range(len(p)), 100 * p.to_numpy() / nav, label=name)  # days since the start
    ax.axhline(0, c="grey", lw=0.8)  # no gain, no loss
    ax.set(xlabel="trading days since the start", ylabel="P&L (% of the fund)", title="Past crises replayed on tonight's portfolio")
    ax.legend(fontsize=8)  # names
    fig.tight_layout()  # no clipped labels
    fig.savefig(OUT_PNG, dpi=120)  # save
    plt.close(fig)  # free memory


def write_md(o: dict) -> None:  # docs/results/crisis_replay.md
    var, es, nav = o["var_99"], o["es_975"], o["nav_inr"]  # tonight's numbers
    worst = max(o["crises"], key=lambda r: r["worst_day_loss"])  # worst single day
    deep = max(o["crises"], key=lambda r: r["worst_loss"])  # deepest crisis
    L = ["# Phase 11: Crisis Replay and stress scenarios", "",
         f"Portfolio: holdings at the close of {o['as_of']}, worth ₹{nav / CR:,.2f} crore. Rules: [ADR 0021](../adr/0021-crisis-replay.md).",
         f"Tonight's sealed {o['method']} forecast: VaR 99% ₹{var / CR:.2f} crore, ES 97.5% ₹{es / CR:.2f} crore, for **one day**.", "",
         "## Past crises on tonight's portfolio", "",
         "| Crisis | Days | Worst day (₹ cr) | x VaR | x ES | Days over VaR | Loss at the end (₹ cr) | Worst point (₹ cr, % fund) | M4 breaches at the time |",
         "|---|---|---|---|---|---|---|---|---|"]
    # one table line per crisis
    L += [f"| {r['crisis']} | {r['days']} | {r['worst_day_loss'] / CR:.2f} on {r['worst_day']} | {r['worst_day_loss'] / var:.1f} | "
          f"{r['worst_day_loss'] / es:.1f} | {r['days_over_var']} | {r['end_loss'] / CR:.2f} | {r['worst_loss'] / CR:.2f} "
          f"({r['worst_loss'] / nav:.1%}) on {r['worst_on']} | {'-' if r['breaches_then'] is None else r['breaches_then']} |" for r in o["crises"]]
    # how to read the table, then the chart
    L += ["", ("A negative loss is a gain. \"Days over VaR\" uses tonight's VaR; \"M4 breaches at the time\" uses the VaR that M4 "
          "forecast then, which had already risen as markets became wilder."), "", "![P&L paths](crisis_replay.png)", "",
          "## What this shows", "",
          (f"- The worst single day ({worst['crisis']}) loses {worst['worst_day_loss'] / var:.1f} times tonight's VaR and "
          f"{worst['worst_day_loss'] / es:.1f} times tonight's ES. VaR says how often a loss is exceeded, not how bad it gets."),
          f"- The deepest crisis ({deep['crisis']}) loses {deep['worst_loss'] / nav:.1%} of the fund over weeks. A 1-day VaR does not cover that.",
          "", "## Hypothetical shocks (instant, ₹ crore)", "",
          "| Shock | India stocks | US stocks | US 10-year | India bond | Total | % fund |", "|---|---|---|---|---|---|---|"]
    # one table line per shock
    L += [f"| {n} | " + " | ".join(f"{x / CR:+.2f}" for x in p.values()) + f" | {p['Total'] / nav:+.1%} |" for n, p in o["shocks"].items()]
    gaps = [r["crisis"] for r in o["crises"] if r["no_data"]]  # crises without the India bond
    L += ["", "## Limits", "",
          f"- No India bond price exists for {', '.join(gaps)}, so that part of the fund is assumed not to move there.",
          "- 2008 uses the Nifty 50 price index instead of the ETF, so it leaves out dividends.",
          "- Five past crises are examples, not a forecast. The next one will be different."]
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")  # save
