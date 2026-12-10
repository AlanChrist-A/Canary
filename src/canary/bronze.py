"""Bronze layer: download each raw file once, keep it, and load its rows into an Iceberg table.

Idempotent: every raw file is saved in data/raw/ (private) and fingerprinted with SHA-256.
A file whose fingerprint is already in the table is skipped, so a rerun adds 0 rows.
Downloads are one file per (source, key, calendar year): per-day calls would mean ~4,000 requests per symbol.
"""  # what this file does

import datetime as dt  # dates
import hashlib  # SHA-256 fingerprints
import io  # read bytes as a file
import json  # Treasury's JSON file
import re  # clean up file names
import time  # polite pause between downloads
from collections.abc import Callable  # type hint for "a function"
from pathlib import Path  # file paths

import pandas as pd  # tables
import pyarrow as pa  # typed tables that Iceberg stores
import requests  # HTTP downloads
from pyiceberg.expressions import EqualTo  # filter "column == value" inside Iceberg

from canary.catalog import get_catalog  # opens the Iceberg catalog
from canary.config import DATA_DIR, universe  # private data folder + what to download

RAW_DIR = DATA_DIR / "raw"  # raw files, exactly as received (git-ignored: licensed data)
PAUSE_SECONDS = 1.0  # wait after each real download, to be polite to the source
META = [("source", pa.string()), ("file_hash", pa.string()), ("ingested_at", pa.timestamp("us", tz="UTC"))]  # lineage

YAHOO_COLS = {"Open": "open", "High": "high", "Low": "low", "Close": "close", "Adj Close": "adj_close",
              "Volume": "volume", "Dividends": "dividends", "Stock Splits": "splits"}  # Yahoo name -> our name
YAHOO_SCHEMA = pa.schema([("symbol", pa.string()), ("date", pa.date32())]  # key columns
                         + [(c, pa.float64()) for c in YAHOO_COLS.values()] + META)  # prices (volume float: can be blank)
ECB_SCHEMA = pa.schema([("currency", pa.string()), ("date", pa.date32()), ("value", pa.float64())] + META)  # per euro
FRED_SCHEMA = pa.schema([("series", pa.string()), ("date", pa.date32()), ("value", pa.float64())] + META)  # blank = holiday


def fetch_yahoo(symbol: str, start: str, end: str) -> bytes:  # one year of daily prices as CSV bytes
    import yfinance as yf  # imported here so other sources don't load it

    end_excl = (dt.date.fromisoformat(end) + dt.timedelta(days=1)).isoformat()  # Yahoo excludes its end day
    df = yf.Ticker(symbol).history(start=start, end=end_excl, auto_adjust=False, actions=True)  # raw, not adjusted
    return df.to_csv().encode()  # CSV text as bytes


def _get(url: str, params: dict) -> bytes:  # HTTP GET that waits and retries when the server is busy
    for wait in (5, 15, 45, None):  # seconds to wait before each retry; None = last try
        r = requests.get(url, params=params, timeout=60)  # one call
        if r.status_code < 500 or wait is None:  # success, a real error, or out of tries
            r.raise_for_status()  # fail loudly on an HTTP error
            return r.content  # the bytes, untouched
        time.sleep(wait)  # 5xx = "busy" (the ECB sends 503 when asked too fast): wait, then retry


def fetch_ecb(currency: str, start: str, end: str) -> bytes:  # ECB reference rates (currency per euro) as CSV
    url = "https://data-api.ecb.europa.eu/service/data/EXR/D." + currency + ".EUR.SP00.A"  # daily spot series
    return _get(url, {"format": "csvdata", "startPeriod": start, "endPeriod": end})  # the CSV bytes


def fetch_fred(series: str, start: str, end: str) -> bytes:  # a FRED series as CSV
    params = {"id": series, "cosd": start, "coed": end}  # series id, start date, end date
    return _get("https://fred.stlouisfed.org/graph/fredgraph.csv", params)  # the CSV bytes


def fetch_treasury(key: str, start: str, end: str) -> bytes:  # today's Treasury par yields (one day only; dates unused)
    return _get("https://home.treasury.gov/api/rates/daily_treasury_yield_curve/current.json", {})  # JSON bytes


def parse_treasury(raw: bytes, key: str) -> pd.DataFrame:  # JSON -> series DGS10, date, value (FRED's columns)
    cur = json.loads(raw)["current"]  # the latest day's curve
    day = dt.datetime.strptime(cur["Date"], "%m/%d/%Y").date()  # "12/09/2026" -> date
    return pd.DataFrame({"series": ["DGS10"], "date": [day], "value": [float(cur[key])]})  # "10 Yr" = DGS10 (same CMT rate)


def _dates(col: pd.Series) -> pd.Series:  # "2024-01-02 00:00:00+05:30" -> date(2024, 1, 2)
    return pd.to_datetime(col.astype(str).str[:10]).dt.date  # keep the exchange's own calendar date (no time-zone shift)


def parse_yahoo(raw: bytes, symbol: str) -> pd.DataFrame:  # Yahoo CSV -> our columns
    df = pd.read_csv(io.BytesIO(raw)) if raw.strip() else pd.DataFrame()  # empty file -> empty table
    if df.empty or "Date" not in df:  # no rows (e.g. before the ETF existed)
        return pd.DataFrame()  # nothing to load
    out = pd.DataFrame({"symbol": symbol, "date": _dates(df["Date"])})  # key columns
    for src, dst in YAHOO_COLS.items():  # copy each price column we know
        out[dst] = pd.to_numeric(df[src], errors="coerce") if src in df else float("nan")  # missing column -> blank
    return out  # one row per trading day


def parse_ecb(raw: bytes, currency: str) -> pd.DataFrame:  # ECB CSV -> currency, date, value
    df = pd.read_csv(io.BytesIO(raw))  # the ECB file has many columns
    return pd.DataFrame({"currency": currency, "date": _dates(df["TIME_PERIOD"]),  # key columns
                         "value": pd.to_numeric(df["OBS_VALUE"], errors="coerce")})  # rate per euro


def parse_fred(raw: bytes, series: str) -> pd.DataFrame:  # FRED CSV -> series, date, value
    df = pd.read_csv(io.BytesIO(raw))  # two columns: observation_date, <series>
    return pd.DataFrame({"series": series, "date": _dates(df.iloc[:, 0]),  # key columns
                         "value": pd.to_numeric(df.iloc[:, 1], errors="coerce")})  # blank or "." -> missing


SOURCES: dict[str, tuple[Callable, Callable, pa.Schema, str]] = {  # source -> (fetch, parse, schema, universe list)
    "yahoo": (fetch_yahoo, parse_yahoo, YAHOO_SCHEMA, "symbols"),  # prices
    "ecb": (fetch_ecb, parse_ecb, ECB_SCHEMA, "currencies"),  # FX
    "fred": (fetch_fred, parse_fred, FRED_SCHEMA, "series"),  # yields + VIX
}
DAILY = {"treasury": (fetch_treasury, parse_treasury, FRED_SCHEMA, "series")}  # daily run only: FRED is a day late (ADR 0017)


def year_chunks(start: str, end: str) -> list[tuple[str, str]]:  # split a date range into calendar years
    s, e = dt.date.fromisoformat(start), dt.date.fromisoformat(end)  # strings -> dates
    return [(max(s, dt.date(y, 1, 1)).isoformat(), min(e, dt.date(y, 12, 31)).isoformat())  # clip to the range
            for y in range(s.year, e.year + 1)]  # one piece per year


def ingest_chunk(source: str, key: str, start: str, end: str, catalog=None, raw_dir: Path = RAW_DIR,
                 keep_partial: bool = True) -> int:  # rows added; keep_partial=False: cache only a file that reaches `end`
    fetch, parse, schema, _ = {**SOURCES, **DAILY}[source]  # the functions for this source
    path = raw_dir / source / f"{re.sub(r'[^A-Za-z0-9._-]', '_', key)}_{start}_{end}.csv"  # e.g. yahoo/SPY_2011-01-01_...
    if path.exists():  # downloaded before
        raw = path.read_bytes()  # the exact bytes we received then
    else:  # never downloaded before
        raw = fetch(key, start, end)  # download
        time.sleep(PAUSE_SECONDS)  # be polite
        if len(raw.strip().splitlines()) < 2:  # empty or header only: no data yet, or a silent Yahoo failure
            return 0  # don't cache it, so the next run asks again
        if keep_partial or str(parse(raw, key)["date"].max()) >= end:  # daily run: a file missing its last day is not kept
            path.parent.mkdir(parents=True, exist_ok=True)  # make the folder
            path.write_bytes(raw)  # keep the raw file (a later run asks again for an incomplete one)
    file_hash = hashlib.sha256(raw).hexdigest()  # fingerprint of this file
    table = (catalog or get_catalog()).create_table_if_not_exists(f"bronze.{source}", schema=schema)  # open/create
    seen = table.scan(row_filter=EqualTo("file_hash", file_hash), selected_fields=("file_hash",), limit=1)  # loaded?
    if seen.to_arrow().num_rows:  # this exact file is already in the table
        return 0  # idempotent: nothing to add
    df = parse(raw, key)  # raw bytes -> typed rows
    if df.empty:  # e.g. a year before the ETF existed
        return 0  # nothing to add
    df["source"], df["file_hash"] = source, file_hash  # lineage: where the row came from
    df["ingested_at"] = pd.Timestamp.now(tz="UTC").floor("us")  # when we loaded it (microseconds, as Iceberg stores)
    table.append(pa.Table.from_pandas(df, schema=schema, preserve_index=False))  # one new Iceberg snapshot
    return len(df)  # how many rows we added


def backfill(source: str, start: str | None = None, end: str | None = None, catalog=None) -> dict[str, int]:  # all keys
    cfg = universe()  # config/universe.toml
    start = start or cfg["backfill"]["start"].isoformat()  # default: 2011-01-01
    end = end or cfg["backfill"]["end"].isoformat()  # default: 2026-11-30
    catalog = catalog or get_catalog()  # open once, reuse for every chunk
    added, failed = {}, []  # key -> rows added; chunks that errored
    for key in cfg[source][SOURCES[source][3]]:  # each symbol / currency / series
        added[key] = 0  # start the count
        for s, e in year_chunks(start, end):  # one calendar year at a time
            try:  # one bad download must not stop the others
                added[key] += ingest_chunk(source, key, s, e, catalog)  # load this year
            except Exception as err:  # noqa: BLE001 - any error; all are re-raised together below
                failed.append(f"{key} {s}: {err}")  # remember it and carry on
    if failed:  # finished what we could; now fail loudly so the CLI/Airflow shows it (a rerun fills the gaps)
        raise RuntimeError(f"{source}: {len(failed)} chunks failed, added {added}: " + "; ".join(failed[:5]))
    return added  # e.g. {"SPY": 4000, ...}


def counts(catalog=None) -> pd.DataFrame:  # rows per source, key and year (for the report)
    catalog = catalog or get_catalog()  # open the catalog
    frames = []  # one small table per source
    for source, (_, _, schema, _) in SOURCES.items():  # every bronze table
        if not catalog.table_exists(f"bronze.{source}"):  # not loaded yet
            continue  # skip it
        key = schema.names[0]  # symbol / currency / series
        df = catalog.load_table(f"bronze.{source}").scan(selected_fields=(key, "date")).to_pandas()  # two columns only
        df["year"] = pd.to_datetime(df["date"]).dt.year  # calendar year of each row
        frames.append(df.groupby([key, "year"]).size().rename("rows").reset_index()  # count per key and year
                      .rename(columns={key: "key"}).assign(source=source))  # common column names
    return pd.concat(frames).pivot_table(index=["source", "key"], columns="year", values="rows", fill_value=0)  # wide


def write_report(path: Path) -> pd.DataFrame:  # save the row-count table as markdown
    table = counts()  # rows per source/key/year
    lines = ["# Bronze row counts (Phase 1)", "", "Rows per source, key and calendar year. 0 = no data that year.", "",
             "| Source | Key | " + " | ".join(str(y) for y in table.columns) + " | Total |",  # header row
             "|---|---|" + "---|" * (len(table.columns) + 1)]  # separator row
    for (source, key), row in table.iterrows():  # one line per source/key
        lines.append(f"| {source} | {key} | " + " | ".join(str(int(v)) for v in row) + f" | {int(row.sum())} |")  # counts
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")  # write the file
    return table  # also returned for printing
