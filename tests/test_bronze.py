"""Tests for the bronze layer: parsing and idempotency (no network needed)."""  # what this file does

import datetime as dt  # dates

from canary import bronze  # the module under test
from canary.catalog import get_catalog  # opens a catalog in a temp folder

FRED_CSV = b"observation_date,DGS10\n2024-01-02,3.95\n2024-01-03,\n2024-01-04,3.99\n"  # one blank value (holiday)


def test_year_chunks_clip_to_range():  # the first and last years are partial
    assert bronze.year_chunks("2011-03-01", "2012-06-30") == [("2011-03-01", "2011-12-31"), ("2012-01-01", "2012-06-30")]


def test_yahoo_dates_keep_exchange_day():  # an IST timestamp must not slip to the previous UTC day
    raw = b"Date,Open,High,Low,Close,Adj Close,Volume,Dividends,Stock Splits\n2024-01-02 00:00:00+05:30,1,2,0.5,1.5,1.4,100,0,0\n"
    df = bronze.parse_yahoo(raw, "NIFTYBEES.NS")  # parse one row
    assert df["date"].iloc[0] == dt.date(2024, 1, 2) and df["adj_close"].iloc[0] == 1.4  # same day, right column


def test_yahoo_empty_file_gives_no_rows():  # a year before the ETF existed
    assert bronze.parse_yahoo(b"", "LTGILTBEES.NS").empty  # nothing to load


def test_fred_blank_is_missing():  # FRED leaves holidays blank
    df = bronze.parse_fred(FRED_CSV, "DGS10")  # parse three rows
    assert len(df) == 3 and df["value"].isna().sum() == 1  # the blank became missing, not zero


def test_rerun_adds_zero_rows(tmp_path, monkeypatch):  # the Phase 1 promise: a second run changes nothing
    calls = []  # count real downloads
    fake_fetch = lambda key, start, end: calls.append(key) or FRED_CSV  # pretend download
    monkeypatch.setitem(bronze.SOURCES, "fred", (fake_fetch, bronze.parse_fred, bronze.FRED_SCHEMA, "series"))  # swap
    monkeypatch.setattr(bronze, "PAUSE_SECONDS", 0)  # no waiting in tests
    catalog = get_catalog(tmp_path / "store")  # a throwaway catalog
    args = ("fred", "DGS10", "2024-01-01", "2024-01-04", catalog, tmp_path / "raw")  # same chunk both times
    assert bronze.ingest_chunk(*args) == 3  # first run loads 3 rows
    assert bronze.ingest_chunk(*args) == 0  # second run adds nothing
    assert len(calls) == 1  # and downloads nothing (raw file reused)


def test_empty_download_is_not_cached(tmp_path, monkeypatch):  # a silent failure must be retried next run
    monkeypatch.setitem(bronze.SOURCES, "fred", (lambda *a: b"", bronze.parse_fred, bronze.FRED_SCHEMA, "series"))
    monkeypatch.setattr(bronze, "PAUSE_SECONDS", 0)  # no waiting in tests
    args = ("fred", "DGS10", "2024-01-01", "2024-01-04", get_catalog(tmp_path / "store"), tmp_path / "raw")  # one chunk
    assert bronze.ingest_chunk(*args) == 0 and not list(tmp_path.rglob("*.csv"))  # nothing loaded, nothing cached
    monkeypatch.setitem(bronze.SOURCES, "fred", (lambda *a: b"DATE,DGS10\n", bronze.parse_fred, bronze.FRED_SCHEMA,
                                                 "series"))  # header only (how Yahoo hid a 2022 outage for C)
    assert bronze.ingest_chunk(*args) == 0 and not list(tmp_path.rglob("*.csv"))  # also not cached
