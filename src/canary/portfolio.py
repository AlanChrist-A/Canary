"""Gold layer: the paper fund's positions (rebalanced monthly) and its daily hypothetical P&L in INR.

Tables: gold.prices_inr (every holding's INR price on the union calendar), gold.ust10y (yield -> price inputs),
gold.positions (units set at
each rebalance, one snapshot per run), gold.pnl_hypothetical (yesterday's units x today's price move).
"""  # what this file does

import datetime as dt  # dates

import pandas as pd  # tables

from canary import bond, config  # US 10-year from yields; config.OPEN (is open-locked running?)
from canary.catalog import get_catalog  # opens the Iceberg catalog
from canary.config import DATA_DIR, locked_window, universe  # private folder, lock dates, fund settings
from canary.silver import _write  # replace an Iceberg table's contents (new snapshot)

GSEC_DIR = DATA_DIR / "manual" / "gsec"  # where you drop the Nifty 10 yr G-Sec index CSV
DELIST_DAYS = 10  # a stock with no real trade for this many days before a rebalance counts as delisted
MIN_HISTORY = 500  # a bond holding is bought only once it has this many daily returns (ADR 0016 amendment)


def load_gsec(folder=GSEC_DIR) -> pd.Series:  # your G-Sec index CSV(s) -> value by date (empty if none yet)
    frames = []  # one table per file
    for path in sorted(folder.glob("*.csv")) if folder.exists() else []:  # every CSV you added
        df = pd.read_csv(path)  # niftyindices.com export
        df.columns = [c.strip().lower() for c in df.columns]  # " Date " -> "date"
        val = next(c for c in df.columns if "total return" in c or c == "close")  # value column
        df["date"] = pd.to_datetime(df["date"], format="mixed").dt.date  # "03-Jan-2011" etc.
        frames.append(df[["date", val]].rename(columns={val: "value"}))  # same columns for every file
    if not frames:  # nothing yet
        return pd.Series(dtype=float, name="GSEC_INDEX")  # empty
    out = pd.concat(frames).drop_duplicates("date").set_index("date")["value"]  # one value per day
    return out.astype(float).sort_index().rename("GSEC_INDEX")  # oldest first


def price_table(prices: pd.DataFrame, series: pd.DataFrame, gsec: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Wide INR prices, one column per holding, on the union calendar. Returns (prices_inr, inputs)."""  # job
    wide = prices.pivot(index="date", columns="symbol", values="adj_close_inr").sort_index()  # stocks/ETFs in INR
    fx = prices.groupby("date")["usdinr"].first().reindex(wide.index)  # USD/INR on each calendar day
    dgs10 = series[series["series"] == "DGS10"].set_index("date")["value"]  # US 10-year yield (%)
    y = dgs10.reindex(wide.index.union(dgs10.index)).ffill().reindex(wide.index)  # US holiday: last yield
    y = y[y.notna() & fx.notna()]  # days with both a yield and an FX rate
    ust = bond.total_return_index(y)  # 10-year total-return index in USD (starts at 100)
    wide["UST10Y"] = ust * fx  # in INR
    wide["GSEC_INDEX"] = gsec.reindex(wide.index)  # your G-Sec index, where it exists (no fill before it starts)
    wide["CASH"] = 1.0  # cash never moves
    inputs = pd.DataFrame({"usdinr": fx, "dgs10": y, "ust_usd": ust})  # raw numbers for the reconciliation sheet
    return wide, inputs  # both tables


def rebalance_days(calendar: pd.Index, start: dt.date) -> list:  # first trading day of each month
    days = pd.Series(calendar[calendar >= start])  # trading days from the start
    return list(days.groupby(pd.to_datetime(days).dt.to_period("M")).min())  # earliest day in each month


def _bond_holding(wide: pd.DataFrame, day) -> str:  # what holds the India bond weight on `day`
    for sym in ["GSEC_INDEX", "LTGILTBEES.NS"]:  # the real index first, then the ETF proxy
        if sym in wide and wide.loc[:day, sym].notna().sum() > MIN_HISTORY:  # 500 returns up to that day
            return sym  # use it
    return "CASH"  # no bond data yet: hold cash


def targets(weights: dict, wide: pd.DataFrame, last_trade: dict, day, etf: dict, currency: dict) -> dict:
    """Target weights for one rebalance day: pick the bond holding and move delisted stocks to the ETF."""  # job
    out = {}  # symbol -> weight
    for sym, w in weights.items():  # each bucket
        if sym == "GSEC":  # India bond bucket
            sym = _bond_holding(wide, day)  # index, ETF or cash
        elif sym in last_trade and (pd.Timestamp(day) - pd.Timestamp(last_trade[sym])).days > DELIST_DAYS:
            sym = etf[currency[sym]]  # delisted: its money goes to the index ETF of its market
        out[sym] = out.get(sym, 0.0) + w  # add (two buckets may land on the same ETF)
    return out  # weights for that day


def build_positions(wide: pd.DataFrame, days: list, weights: dict, nav0: float, last_trade: dict, etf: dict,
                    currency: dict) -> pd.DataFrame:  # units of each holding set at each rebalance
    rows, units = [], {}  # output rows; current holdings (symbol -> units)
    for day in days:  # each rebalance, oldest first
        nav = nav0 if not units else sum(u * wide.at[day, s] for s, u in units.items())  # fund value at today's close
        tgt = targets(weights, wide, last_trade, day, etf, currency)  # what we want to hold
        units = {s: w * nav / wide.at[day, s] for s, w in tgt.items()}  # buy/sell to the target at today's close
        rows += [{"rebalance_date": day, "symbol": s, "weight": tgt[s], "units": u, "price_inr": wide.at[day, s],
                  "value_inr": u * wide.at[day, s], "nav_inr": nav} for s, u in units.items()]  # one row each
    return pd.DataFrame(rows)  # the positions history


def hypothetical_pnl(wide: pd.DataFrame, positions: pd.DataFrame) -> pd.DataFrame:
    """Day T's P&L = units held at the close of T-1 x (price on T - price on T-1), per holding, in INR."""  # rule
    u = positions.pivot(index="rebalance_date", columns="symbol", values="units")  # units per rebalance
    u = u.reindex(wide.index).ffill().fillna(0.0)  # units held at each day's close
    held = u.shift(1)  # units during day T = what we held at the close of T-1
    p = wide[u.columns]  # prices of the holdings
    pnl = held * p.diff()  # price move x units, per holding
    first = positions["rebalance_date"].min()  # no P&L before the fund exists
    df = pd.DataFrame({"units": held.stack(future_stack=True), "price_prev": p.shift(1).stack(future_stack=True),
                       "price": p.stack(future_stack=True), "pnl_inr": pnl.stack(future_stack=True)})  # long table
    df = df[df["units"].fillna(0) != 0].reset_index()  # only what we held
    df = df[df["date"] > first].reset_index(drop=True)  # from the day after the first purchase
    if df["pnl_inr"].isna().any():  # a held asset with no price = a bug, never silently zero
        raise ValueError(f"missing prices for held assets: {df[df['pnl_inr'].isna()].head()}")
    return df  # date, symbol, units, price_prev, price, pnl_inr


def run(catalog=None, through: dt.date | None = None) -> dict:  # gold.* tables; with `through`: live.* tables (Phase 7)
    catalog = catalog or get_catalog()  # open the catalog
    cfg = universe()  # fund settings
    lock_start, lock_end = locked_window()  # never compute inside the locked window (live: only as inputs)
    opening = config.OPEN and through == lock_end  # Phase 9: `canary open-locked` builds the locked.* tables
    ns = "gold" if through is None else "locked" if opening else "live"  # development, locked or live tables
    if through is not None and through <= lock_end and not opening:  # a live day must come after the lock
        raise ValueError(f"live day {through} is not after the locked window (ends {lock_end})")  # refuse
    prices = catalog.load_table("silver.prices").scan().to_pandas()  # instruments in INR
    prices = prices[prices["date"] < lock_start] if through is None else prices[prices["date"] <= through]  # cut-off
    series = catalog.load_table("silver.series").scan().to_pandas()  # yields
    wide, inputs = price_table(prices, series, load_gsec())  # INR price of every holding
    real = prices[~prices["is_carried_forward"]]  # days the stock really traded
    last_trade = real.groupby("symbol")["date"].max().to_dict()  # its last real trade
    p = cfg["portfolio"]  # fund settings
    need = [s for s in p["weights"] if s != "GSEC"]  # holdings that must have a price on day one
    start = wide[need].dropna().index.min()  # first day every holding has a price
    days = rebalance_days(wide.index, max(start, p["start"]))  # monthly rebalance days
    positions = build_positions(wide, days, p["weights"], p["nav_inr"], last_trade, p["etf"], cfg["instruments"])
    pnl = hypothetical_pnl(wide, positions)  # daily P&L per holding
    if through is not None and not opening:  # live: locked-day P&L is never stored (ADR 0017)
        pnl = pnl[pnl["date"] > lock_end].reset_index(drop=True)  # only days after the lock
    long_prices = wide.stack(future_stack=True).dropna().rename("price_inr").reset_index()  # date, symbol, price (long: dots in names are unsafe)
    ust = inputs.dropna().reset_index()  # date, usdinr, dgs10, ust_usd: how the 10-year was priced
    for name, df in [(f"{ns}.prices_inr", long_prices), (f"{ns}.ust10y", ust), (f"{ns}.positions", positions),
                     (f"{ns}.pnl_hypothetical", pnl)]:  # every table
        _write(catalog, name, df)  # one new snapshot each (old versions stay readable)
    total = pnl.groupby("date")["pnl_inr"].sum()  # fund P&L per day
    last = positions[positions["rebalance_date"] == positions["rebalance_date"].max()].set_index("symbol")["units"]  # units held now
    return {"first_day": days[0], "rebalances": len(days), "pnl_days": len(total),
            "nav_end": round((last * wide.iloc[-1][last.index]).sum()), "worst_day": round(total.min()), "best_day": round(total.max())}
