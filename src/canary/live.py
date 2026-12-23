"""Phase 7 daily live run (ARCHITECTURE §7): fetch day T, rebuild silver and the live gold tables, score earlier
sealed forecasts, seal a forecast for the next trading day, and open a GitHub issue on any problem.

Locked window (ADR 0017): locked days are model inputs only. No forecast or score for a locked day is made,
and no locked-day P&L is stored or published. A sealed forecast file is never rewritten.
"""  # what this file does

import datetime as dt  # dates
import functools  # cache
import json  # forecast files
import time  # waits between retries

import exchange_calendars as xc  # official NSE/BSE and NYSE holiday calendars
import pandas as pd  # tables

from canary import alerts, bronze, portfolio, silver  # issues, downloads, cleaning, fund
from canary.backtest import stats as bt  # Kupiec and the traffic light
from canary.backtest.walk import inputs, values_at  # live tables -> returns, units, prices, loss
from canary.catalog import get_catalog  # the Iceberg catalog
from canary.config import (  # project settings
    RESULTS_DIR,  # public results folder
    assert_outside_lock,  # refuses locked days
    locked_window,  # lock dates
    mlflow_experiment,  # local MLflow store
    universe,  # what to download
)
from canary.risk import methods as m  # M1-M6

LIVE_DIR = RESULTS_DIR / "live"  # public live results
FORECASTS = LIVE_DIR / "forecasts"  # one sealed file per day: <as_of>.json
SCORES = LIVE_DIR / "scores.csv"  # every scored forecast with its real loss
LATEST = LIVE_DIR / "latest.json"  # the newest forecast and score, for the dashboard
T_DF = LIVE_DIR / "t_df.json"  # monthly t refit log (retrain job)
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))  # India time
WAITS = (30, 120, 300)  # seconds before retry 1, 2 and 3 of a failed download
MARKET = {"INR": "XBOM", "USD": "XNYS"}  # instrument currency -> its exchange calendar
NSE_OPEN = dt.time(9, 15)  # India time; a forecast for a day must exist before this
LIVE_START = locked_window()[1] + dt.timedelta(days=1)  # first live day: 2026-12-01
COLS = ["as_of", "date", "method", "var_99", "es_975", "var_975", "loss", "breach"]  # scores.csv columns


def today_ist() -> dt.date:  # today's date in India
    return dt.datetime.now(IST).date()  # the run's calendar day


def data_day(run_date: dt.date) -> dt.date:  # the close we process: the last weekday before the run date
    d = run_date - dt.timedelta(days=1)  # yesterday
    while d.weekday() >= 5:  # Saturday or Sunday
        d -= dt.timedelta(days=1)  # step back to Friday
    return d  # e.g. a Saturday run processes Friday


def is_open(market: str, day: dt.date) -> bool:  # did this exchange trade on `day`?
    cal = _calendar(market)  # NSE/BSE or NYSE holidays
    if pd.Timestamp(day) > cal.last_session:  # holidays for that year not published in the package yet
        return day.weekday() < 5  # assume a weekday is open: a real holiday then shows as a late-source issue
    return bool(cal.is_session(pd.Timestamp(day)))  # True on a trading day


@functools.cache  # build each calendar once per run
def _calendar(market: str) -> xc.ExchangeCalendar:  # the package's default range (XBOM: to the last recorded year)
    return xc.get_calendar(market)  # update exchange_calendars when it adds a new year


def ecb_open(day: dt.date) -> bool:  # does the ECB publish rates that day? (TARGET calendar)
    easter = (pd.Timestamp(day.year, 1, 1) + pd.offsets.Easter()).date()  # Easter Sunday of that year
    shut = {dt.date(day.year, 1, 1), easter - dt.timedelta(days=2), easter + dt.timedelta(days=1),  # New Year, Good Fri, Easter Mon
            dt.date(day.year, 5, 1), dt.date(day.year, 12, 25), dt.date(day.year, 12, 26)}  # Labour Day, Christmas
    return day.weekday() < 5 and day not in shut  # weekdays except those


def bond_open(day: dt.date) -> bool:  # does Treasury publish a yield? NYSE days minus Columbus and Veterans Day
    columbus = day.month == 10 and day.weekday() == 0 and 8 <= day.day <= 14  # second Monday of October
    veterans = day.month == 11 and (day.day == 11 or (day.day, day.weekday()) in {(10, 4), (12, 0)})  # 11 Nov or observed
    return is_open("XNYS", day) and not (columbus or veterans)  # bond market open


def fetch(day: dt.date, catalog) -> list[str]:  # download LIVE_START..day for every source; returns problems
    cfg = universe()  # what to download
    problems = []  # what could not be fetched
    for source, (_, _, _, names) in {**bronze.SOURCES, **bronze.DAILY}.items():  # every source
        for key in cfg[source][names]:  # every symbol / currency / series
            for wait in (*WAITS, None):  # 3 retries with growing waits; None = out of tries
                try:  # one download
                    bronze.ingest_chunk(source, key, LIVE_START.isoformat(), day.isoformat(), catalog,
                                        keep_partial=False)  # a file without `day` is not cached, so a rerun asks again
                    break  # done with this key
                except Exception as err:  # noqa: BLE001 - any download error counts
                    if wait is None:  # out of tries
                        problems.append(f"fetch {source} {key}: {err}")  # report it
                    else:  # try again
                        time.sleep(wait)  # back off first
    return problems  # empty = all fetched


def freshness(day: dt.date, catalog) -> list[str]:  # is every source's value for `day` here? (late source check)
    cfg = universe()  # instruments and currencies
    rows = {name: catalog.load_table(f"bronze.{name}").scan().to_pandas() for name in ("yahoo", "ecb", "fred")}  # raw
    have = {(k, d) for name, df in rows.items() for k, d in zip(df.iloc[:, 0], df["date"])}  # (key, day) loaded
    if catalog.table_exists("bronze.treasury"):  # Treasury fills FRED's lag
        t = catalog.load_table("bronze.treasury").scan().to_pandas()  # its rows
        have |= set(zip(t["series"], t["date"]))  # add them
    late = [s for s, cur in cfg["instruments"].items() if is_open(MARKET[cur], day) and (s, day) not in have]  # prices
    late += [c for c in cfg["ecb"]["currencies"] if ecb_open(day) and (c, day) not in have]  # FX
    late += ["DGS10"] if bond_open(day) and ("DGS10", day) not in have else []  # US 10-year yield
    return [f"late source: {k} has no value for {day}" for k in late]  # one line each


def forecast(day: dt.date, returns: pd.DataFrame, units: pd.DataFrame, prices: pd.DataFrame) -> dict:  # all methods
    pos = values_at(day, units, prices)  # INR held at the close of `day`
    out = {"as_of": str(day), "target": "the next trading day after as_of (either market)",  # what it forecasts
           "nav_inr": round(float(pos.sum()), 2), "methods": {}}  # fund value; results below
    for name, fn in m.METHODS.items():  # the 7 frozen variants, exactly as backtested
        f = fn(day, pos, returns)  # same call as the walk-forward engine
        out["methods"][name] = {k: round(f[k], 2) for k in ("var_99", "es_975", "var_975")}  # rupees, 2 d.p.
    return out  # one sealed forecast


def score(loss: pd.Series, days: pd.Index) -> pd.DataFrame:  # every sealed forecast whose target day has a loss
    rows = []  # one row per (forecast, method)
    for path in sorted(FORECASTS.glob("*.json")):  # each sealed file, oldest first
        f = json.loads(path.read_text(encoding="utf-8"))  # its numbers
        as_of = dt.date.fromisoformat(f["as_of"])  # the close it was made at
        later = days[days > as_of]  # trading days after it
        if not len(later) or later[0] not in loss.index:  # outcome not known yet
            continue  # score it on a later run
        t = later[0]  # the day it forecast
        assert_outside_lock(t)  # never score a locked day
        for name, v in f["methods"].items():  # each method
            rows.append({"as_of": as_of, "date": t, "method": name, **v, "loss": round(float(loss[t]), 2),
                         "breach": bool(loss[t] > v["var_99"])})  # outcome + breach flag
    return pd.DataFrame(rows, columns=COLS)  # empty with the right columns if nothing to score


def in_time(day: dt.date, now: dt.datetime) -> bool:  # can a forecast made now still come before its outcome?
    target = day + dt.timedelta(days=1)  # the day after the data
    while target.weekday() >= 5 or not (is_open("XBOM", target) or is_open("XNYS", target)):  # weekend or both shut
        target += dt.timedelta(days=1)  # one day on
    return now < dt.datetime.combine(target, NSE_OPEN, IST)  # before trading starts in India


def missed(day: dt.date) -> str | None:  # self-check: was the previous trading day sealed?
    sealed = sorted(dt.date.fromisoformat(p.stem) for p in FORECASTS.glob("*.json"))  # days with a forecast
    prev = data_day(day)  # the weekday before `day`
    while not (is_open("XBOM", prev) or is_open("XNYS", prev)):  # skip days both markets were shut
        prev = data_day(prev)  # one more weekday back
    if sealed and sealed[0] <= prev and prev not in sealed:  # the live record had started, but that day is missing
        return f"No forecast was sealed for {prev}: the schedule did not run or the run failed"  # say so
    return None  # all good


def _table(df: pd.DataFrame) -> str:  # a small table as fixed-width text for an issue body
    return "```\n" + df.to_string(index=False) + "\n```"  # code block keeps the columns lined up


def run(run_date: dt.date | None = None, catalog=None) -> dict:  # the whole daily job
    run_date = run_date or today_ist()  # default: today in India
    day = data_day(run_date)  # the close we process
    assert_outside_lock(day)  # a live day is never a locked day
    if not (is_open("XBOM", day) or is_open("XNYS", day)):  # both markets shut: no new data
        return {"as_of": str(day), "status": "holiday"}  # nothing to do
    catalog = catalog or get_catalog()  # open the catalog
    problems = fetch(day, catalog)  # 1. download
    problems += freshness(day, catalog) if not problems else []  # late source check
    if not problems:  # 2-3. rebuild only from complete data
        try:  # data checks or a missing price raise here
            silver.run(catalog)  # silver + Great Expectations + mismatch table
            portfolio.run(catalog, through=day)  # live positions and P&L
        except Exception as err:  # noqa: BLE001 - any build error stops the forecast
            problems.append(f"build: {err}")  # report it
    if problems:  # no forecast on a bad day: a missing forecast is honest, a wrong one is not
        body = "No forecast was sealed.\n\n" + "\n".join(f"- {p}" for p in problems)  # issue text
        return {"as_of": str(day), "status": "failed", "problems": problems,
                "alert": alerts.open_issue(f"Daily run failed for {day}", body)}  # 8. alert
    returns, units, prices, loss = inputs(catalog, ns="live")  # live tables
    sent = {}  # alerts raised this run
    mism = catalog.load_table("gold.source_mismatches").scan().to_pandas()  # ECB vs Yahoo gaps
    mism = mism[mism["date"] == day]  # only today's
    if len(mism):  # sources disagree by more than 0.5%
        sent["mismatch"] = alerts.open_issue(f"Source mismatch on {day}", _table(mism))  # alert
    scores = score(loss, prices.index)  # 4. score every forecast whose outcome is known
    LIVE_DIR.mkdir(parents=True, exist_ok=True)  # make the folder
    scores.to_csv(SCORES, index=False)  # rebuilt in full each run, so a rerun gives the same file
    hit = scores[(scores["date"] == day) & scores["breach"]]  # breaches on `day`
    if len(hit):  # the loss beat VaR 99%
        sent["breach"] = alerts.open_issue(f"VaR 99% breach on {day}", _table(hit))  # alert
    gap = missed(day)  # self-check
    if gap:  # a day without a forecast
        sent["missed"] = alerts.open_issue(gap, "Check the scheduler log (.local/daily.log or Actions).")  # alert
    path = FORECASTS / f"{day}.json"  # 5-6. today's sealed forecast
    if not path.exists() and in_time(day, dt.datetime.now(IST)):  # never rewritten, never made after the market opens
        FORECASTS.mkdir(parents=True, exist_ok=True)  # make the folder
        path.write_text(json.dumps(forecast(day, returns, units, prices), indent=2) + "\n", encoding="utf-8")  # seal
    newest = max(FORECASTS.glob("*.json"))  # a late run seals nothing, so this can be an older day
    latest = {"forecast": json.loads(newest.read_text(encoding="utf-8")),  # newest forecast
              "scored_today": scores[scores["date"] == day].astype({"date": str, "as_of": str}).to_dict("records")}
    LATEST.write_text(json.dumps(latest, indent=2) + "\n", encoding="utf-8")  # for the dashboard
    return {"as_of": str(day), "status": "ok", "sealed": path.name if path.exists() else "none: too late", "scored": len(scores), "alerts": sent}  # summary


def t_refit(catalog=None) -> dict:  # retrain job: record this month's M4/M6 t refit (monitoring only)
    catalog = catalog or get_catalog()  # open the catalog
    returns, units, prices, _ = inputs(catalog, ns="live")  # live tables
    day = prices.index.max()  # newest close
    nu, refit = m._refit_df(day, values_at(day, units, prices), returns)  # the same rule the daily run uses
    log = json.loads(T_DF.read_text(encoding="utf-8")) if T_DF.exists() else {}  # earlier months
    log[f"{day:%Y-%m}"] = {"refit_day": str(refit), "df": round(nu, 3), "holdings_as_of": str(day)}  # this month
    T_DF.write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")  # save
    mlflow = mlflow_experiment("phase7-retrain")  # local MLflow store
    with mlflow.start_run(run_name=f"t refit {day:%Y-%m}"):  # one run per month
        mlflow.log_params({"refit_day": str(refit), "holdings_as_of": str(day)})  # inputs
        mlflow.log_metric("df", nu)  # the fitted degrees of freedom
    return log[f"{day:%Y-%m}"]  # this month's entry


def record(path=RESULTS_DIR / "live_record.md") -> pd.DataFrame:  # weekly job: the live track record so far
    s = pd.read_csv(SCORES) if SCORES.exists() else pd.DataFrame(columns=COLS)  # every scored forecast
    rows = []  # one per method
    for name, g in s.groupby("method", sort=False):  # each method
        x, t = int(g["breach"].sum()), len(g)  # breaches, days
        rows.append({"method": name, "days": t, "breaches": x, "expected": t * bt.P, "p_pof": bt.kupiec(x, t)[1],
                     "zone": bt.traffic_light(int(g["breach"].tail(250).sum()))})  # Kupiec + last-250-day zone
    tab = pd.DataFrame(rows, columns=["method", "days", "breaches", "expected", "p_pof", "zone"])  # table
    first = s["date"].min() if len(s) else "none yet"  # first scored day
    lines = ["# Live track record (sealed forecasts)", "",  # title
             f"Scored days from {first}. Each forecast was committed to git before its outcome existed.",
             "Breach = loss > VaR 99%. Too few days for strong conclusions: about 2.5 breaches a year are expected.", "",
             "| Method | Days | Breaches (exp.) | Kupiec p | Traffic light (last 250 days) |", "|---|---|---|---|---|"]
    lines += [f"| {r.method} | {r.days} | {r.breaches} ({r.expected:.2f}) | {r.p_pof:.3f} | {r.zone} |"
              for r in tab.itertuples()]  # one line per method
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")  # save
    return tab  # also shown in the terminal
