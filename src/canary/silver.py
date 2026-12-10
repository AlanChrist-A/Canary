"""Silver layer: typed, cleaned, calendar-aligned INR data, rebuilt from bronze every run.

Tables: silver.fx (USD/INR), silver.prices (instruments on the union calendar, in INR),
silver.series (yields and VIX), silver.price_rejects (bad prices removed), gold.source_mismatches (ECB vs Yahoo FX).
Great Expectations checks run first; if any fails, nothing is written.
"""  # what this file does

import pandas as pd  # tables
import pyarrow as pa  # typed tables that Iceberg stores

from canary import nse, quality  # NSE files you download; data rules
from canary.catalog import get_catalog  # opens the Iceberg catalog
from canary.config import universe  # instruments and their currencies
from canary.killshot import drop_bad_prices  # the >25%-jump rule from Phase 0

MISMATCH_TOL = 0.005  # two sources disagree if they differ by more than 0.5%


def _latest(catalog, name: str, keys: list[str]) -> pd.DataFrame:  # a bronze table, one row per key
    df = catalog.load_table(name).scan().to_pandas()  # whole table (small: ~30k rows)
    return df.sort_values("ingested_at").drop_duplicates(keys, keep="last")  # a re-download replaces the older row


def build_fx(ecb: pd.DataFrame) -> pd.DataFrame:  # ECB euro rates -> USD/INR (ADR 0012)
    wide = ecb.pivot_table(index="date", columns="currency", values="value")  # one column per currency
    fx = (wide["INR"] / wide["USD"]).dropna().rename("usdinr").reset_index()  # rupees per dollar, days both exist
    return fx.sort_values("date").reset_index(drop=True)  # oldest first


def build_prices(yahoo: pd.DataFrame, fx: pd.DataFrame, currencies: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Clean each instrument, put all on the union calendar, convert to INR. Returns (prices, rejects)."""  # job
    clean, rejects, traded = {}, [], set()  # symbol -> clean rows; dropped bad prices; every day a market traded
    for symbol in currencies:  # each instrument the fund can hold
        s = yahoo[yahoo["symbol"] == symbol].set_index("date").sort_index()  # its rows, by date
        s = s[s["adj_close"] > 0]  # a price must be positive (blank or zero = no trade)
        traded |= set(s.index)  # the market was open that day, even if its price turns out bad
        kept, _ = drop_bad_prices(s["adj_close"])  # remove >25% jumps from the last good price
        rejects += [{"symbol": symbol, "date": d, "adj_close": v} for d, v in s["adj_close"].drop(kept.index).items()]
        clean[symbol] = s.loc[kept.index, ["close", "adj_close"]]  # total-return price + plain close
    calendar = sorted(traded)  # union calendar: any market traded
    rate = fx.set_index("date")["usdinr"].reindex(calendar).ffill()  # FX on every calendar day (last known rate)
    frames = []  # one table per instrument
    for symbol, c in clean.items():  # put each on the calendar
        days = [d for d in calendar if d >= c.index.min()]  # from its first trade (no prices before it existed)
        df = c.reindex(days)  # gaps where this market was shut
        df["is_carried_forward"] = df["adj_close"].isna()  # flag the gaps before filling them
        df = df.ffill()  # holiday: reuse the last price (past only, no look-ahead)
        df["usdinr"] = rate.reindex(days).to_numpy()  # FX for each day
        mult = df["usdinr"] if currencies[symbol] == "USD" else 1.0  # only USD prices are converted
        df["close_inr"], df["adj_close_inr"] = df["close"] * mult, df["adj_close"] * mult  # rupee prices
        frames.append(df.assign(symbol=symbol, currency=currencies[symbol]).rename_axis("date").reset_index())
    prices = pd.concat(frames, ignore_index=True).dropna(subset=["adj_close_inr"])  # drop days before the first FX
    cols = ["symbol", "date", "currency", "close", "adj_close", "usdinr", "close_inr", "adj_close_inr",
            "is_carried_forward"]  # final column order
    return prices[cols], pd.DataFrame(rejects, columns=["symbol", "date", "adj_close"])  # both tables


def build_series(yahoo: pd.DataFrame, fred: pd.DataFrame, treasury: pd.DataFrame | None = None) -> pd.DataFrame:
    """Yields and VIX on their own calendars. Treasury fills only days FRED has not published yet."""  # job
    if treasury is not None and len(treasury):  # daily run: today's yield before FRED has it
        have = set(zip(fred["series"], fred["date"]))  # (series, day) pairs FRED already has
        new = treasury[[(s, d) not in have for s, d in zip(treasury["series"], treasury["date"])]]  # only the missing ones
        fred = pd.concat([fred, new], ignore_index=True)  # FRED wins wherever both exist
    vix = yahoo[yahoo["symbol"] == "^INDIAVIX"][["symbol", "date", "close"]]  # India VIX level
    vix = vix.rename(columns={"symbol": "series", "close": "value"})  # same columns as FRED
    out = pd.concat([fred[["series", "date", "value"]], vix], ignore_index=True)  # one long table
    return out.dropna(subset=["value"]).sort_values(["series", "date"]).reset_index(drop=True)  # blank = holiday


def cross_check(fx: pd.DataFrame, yahoo: pd.DataFrame, tol: float = MISMATCH_TOL) -> tuple[pd.DataFrame, int]:
    y = yahoo[yahoo["symbol"] == "INR=X"][["date", "close"]].rename(columns={"close": "value_b"})  # Yahoo USD/INR
    df = fx.rename(columns={"usdinr": "value_a"}).merge(y, on="date")  # days both sources have
    df["diff_pct"] = (df["value_b"] / df["value_a"] - 1).abs()  # how far apart, as a fraction
    df = df.assign(check="usdinr", source_a="ecb", source_b="yahoo:INR=X")  # label the comparison
    out = df[df["diff_pct"] > tol][["check", "date", "source_a", "value_a", "source_b", "value_b", "diff_pct"]]
    return out.reset_index(drop=True), len(df)  # (days that disagree, days compared)


def _write(catalog, name: str, df: pd.DataFrame) -> None:  # replace an Iceberg table's contents (new snapshot)
    data = pa.Table.from_pandas(df, preserve_index=False)  # pandas -> arrow
    catalog.create_namespace_if_not_exists(name.split(".")[0])  # silver / gold namespace
    table = catalog.create_table_if_not_exists(name, schema=data.schema)  # create on the first run
    table.overwrite(data)  # new snapshot; older snapshots stay readable (time travel)


def write_report(mismatches: pd.DataFrame, compared: int, path) -> None:  # summary only: no raw licensed prices are committed
    by_year = mismatches.groupby(pd.to_datetime(mismatches["date"]).dt.year)["diff_pct"].agg(["count", "max"])
    summary = (f"ECB USD/INR vs Yahoo INR=X, tolerance {MISMATCH_TOL:.1%}. Days compared: {compared}."
               f" Days over tolerance: {len(mismatches)} ({len(mismatches) / compared:.1%}).")  # headline numbers
    lines = ["# Source mismatches (Phase 2)", "", summary, "", "| Year | Days over | Worst gap |", "|---|---|---|"]
    lines += [f"| {y} | {int(r['count'])} | {r['max']:.2%} |" for y, r in by_year.iterrows()]  # one line per year
    note = ("Rows are in the Iceberg table `gold.source_mismatches`. ECB fixes at 14:15 CET while Yahoo"
            " uses its own close, so small gaps are normal; large ones point to a bad price on one side.")  # meaning
    lines += ["", note]  # explain the numbers
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")  # write the file


def run(catalog=None, report_path=None) -> dict:  # build, check, write
    catalog = catalog or get_catalog()  # open the catalog
    yahoo = _latest(catalog, "bronze.yahoo", ["symbol", "date"])  # prices
    ecb = _latest(catalog, "bronze.ecb", ["currency", "date"])  # euro rates
    fred = _latest(catalog, "bronze.fred", ["series", "date"])  # yields + US VIX
    fx = build_fx(ecb)  # USD/INR
    prices, rejects = build_prices(yahoo, fx, universe()["instruments"])  # instruments in INR
    tsy = _latest(catalog, "bronze.treasury", ["series", "date"]) if catalog.table_exists("bronze.treasury") else None  # Treasury rows, if the daily run loaded any
    series = build_series(yahoo, fred, tsy)  # yields and VIX (Treasury fills FRED's one-day lag)
    checks = quality.check_silver(prices, fx, series)  # Great Expectations
    if any(c["failed"] for c in checks):  # a broken rule stops the pipeline
        raise RuntimeError(f"data checks failed, silver not written: {[c for c in checks if c['failed']]}")
    mismatches, compared = cross_check(fx, yahoo)  # ECB vs Yahoo
    nse_rows = len(nse.load_bhavcopies())  # NSE files you dropped in data/manual/bhavcopy (0 until then)
    for name, df in [("silver.fx", fx), ("silver.prices", prices), ("silver.series", series),
                     ("silver.price_rejects", rejects), ("gold.source_mismatches", mismatches)]:  # every table
        _write(catalog, name, df)  # one new snapshot each
    if report_path:  # the committed summary
        write_report(mismatches, compared, report_path)  # docs/results/source_mismatches.md
    return {"prices": len(prices), "fx": len(fx), "series": len(series), "rejects": len(rejects),
            "mismatches": len(mismatches), "nse_rows": nse_rows, "checks": checks}  # summary
