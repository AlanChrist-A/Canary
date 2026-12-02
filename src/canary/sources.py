"""Phase 0 download helpers: ECB FX rates and Yahoo prices, cached on disk.

Raw prices are licensed data, so the cache lives in data/ (git-ignored) and is never committed.
In Phase 1 these become proper bronze-layer ingest modules.
"""  # what this file does

import io  # lets pandas read text we already downloaded
from collections.abc import Callable  # type hint for "a function"

import pandas as pd  # tables and time series
import requests  # HTTP downloads
import yfinance as yf  # Yahoo Finance prices

from canary.config import DATA_DIR  # where private raw data is kept

CACHE = DATA_DIR / "cache"  # one parquet file per download
ECB_API = "https://data-api.ecb.europa.eu/service/data/EXR/"  # ECB exchange-rate data endpoint


def _cached(name: str, fetch: Callable[[], pd.Series]) -> pd.Series:  # reuse a saved download, else fetch it once
    path = CACHE / f"{name}.parquet"  # file name for this download
    if path.exists():  # already downloaded before
        return pd.read_parquet(path)["value"]  # read it back from disk
    series = fetch()  # download it now
    CACHE.mkdir(parents=True, exist_ok=True)  # make the cache folder if missing
    series.rename("value").to_frame().to_parquet(path)  # save as a one-column table
    return series  # hand the fresh data back


def ecb_rate(cur: str, start: str, end: str) -> pd.Series:  # units of `cur` per 1 euro, one value per ECB day
    def fetch() -> pd.Series:  # the actual download, used only on a cache miss
        url = ECB_API + "D." + cur + ".EUR.SP00.A"  # daily (D), cur per EUR, spot (SP00), average (A) series key
        params = {"format": "csvdata", "startPeriod": start, "endPeriod": end}  # ask for CSV in our date range
        r = requests.get(url, params=params, timeout=60)  # one request to the ECB API
        r.raise_for_status()  # stop loudly on an HTTP error
        df = pd.read_csv(io.StringIO(r.text), usecols=["TIME_PERIOD", "OBS_VALUE"], parse_dates=["TIME_PERIOD"])  # date + value
        return df.set_index("TIME_PERIOD")["OBS_VALUE"].astype(float)  # a date-indexed series

    return _cached(f"ecb_{cur}_{start}_{end}", fetch)  # cache key includes the dates


def usdinr_ecb(start: str, end: str) -> pd.Series:  # rupees per 1 US dollar, from ECB (ADR 0012)
    inr_per_eur = ecb_rate("INR", start, end)  # e.g. 100.89 rupees per euro
    usd_per_eur = ecb_rate("USD", start, end)  # e.g. 1.09 dollars per euro
    return (inr_per_eur / usd_per_eur).dropna()  # (INR/EUR) / (USD/EUR) = INR per USD


def yahoo_close(ticker: str, start: str, end: str) -> pd.Series:  # split- and dividend-adjusted daily close
    def fetch() -> pd.Series:  # the actual download, used only on a cache miss
        df = yf.Ticker(ticker).history(start=start, end=end, auto_adjust=True)  # Yahoo's `end` day is excluded
        close = df["Close"]  # adjusted close price column
        close.index = close.index.tz_localize(None).normalize()  # drop the time zone, keep the calendar date
        return close  # a date-indexed series

    return _cached(f"yahoo_{ticker}_{start}_{end}", fetch)  # cache key includes the dates
