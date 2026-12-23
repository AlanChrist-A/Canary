"""Phase 7 tests: calendars, the lock rule for live days, Treasury fill-in, sealing, scoring, alerts (no network)."""

import datetime as dt  # dates
import json  # forecast files

import pandas as pd  # tables
import pytest  # test helpers

from canary import alerts, bronze, live, silver  # modules under test
from canary.catalog import get_catalog  # throwaway catalogs
from canary.config import assert_outside_lock  # the live-day lock guard

D = dt.date  # short name for dates
TSY = json.dumps({"current": {"Date": "12/09/2026", "10 Yr": "4.92"}}, indent=2).encode()  # Treasury file (pretty, as served)


@pytest.fixture
def tmp_live(tmp_path, monkeypatch):  # point every live output at a temp folder
    monkeypatch.setattr(live, "LIVE_DIR", tmp_path)  # live folder
    monkeypatch.setattr(live, "FORECASTS", tmp_path / "forecasts")  # sealed files
    monkeypatch.setattr(live, "SCORES", tmp_path / "scores.csv")  # scores
    (tmp_path / "forecasts").mkdir()  # make the folder
    return tmp_path  # for the test to use


def seal(folder, as_of: str, var99: float) -> None:  # write one fake sealed forecast
    f = {"as_of": as_of, "methods": {"M4": {"var_99": var99, "es_975": var99, "var_975": var99 * 0.8}}}  # one method
    (folder / "forecasts" / f"{as_of}.json").write_text(json.dumps(f), encoding="utf-8")  # save


def test_data_day_is_last_weekday():  # Tue-Sat runs process Mon-Fri; a Monday run processes Friday
    assert live.data_day(D(2026, 12, 12)) == D(2026, 12, 11)  # Saturday -> Friday
    assert live.data_day(D(2026, 12, 8)) == D(2026, 12, 7)  # Tuesday -> Monday
    assert live.data_day(D(2026, 12, 14)) == D(2026, 12, 11)  # Monday -> Friday


def test_holiday_calendars():  # holidays are not "late sources"
    assert not live.is_open("XNYS", D(2026, 12, 25)) and not live.is_open("XBOM", D(2026, 12, 25))  # Christmas
    assert live.is_open("XNYS", D(2026, 12, 9)) and live.is_open("XBOM", D(2026, 12, 9))  # an ordinary Wednesday
    assert not live.ecb_open(D(2026, 4, 3)) and live.ecb_open(D(2026, 4, 2))  # Good Friday 2026 / the day before
    assert live.is_open("XNYS", D(2026, 11, 11)) and not live.bond_open(D(2026, 11, 11))  # Veterans Day: stocks only


def test_live_lock_guard():  # locked days refused, days after the lock allowed
    with pytest.raises(ValueError, match="locked window"):  # a locked day
        assert_outside_lock(D(2026, 6, 1))  # refused
    assert_outside_lock(D(2026, 12, 1))  # first live day: allowed
    assert_outside_lock(D(2024, 12, 31))  # before the lock: allowed (the backtest has its own stricter guard)


def test_treasury_fills_only_fred_gaps():  # FRED wins where both exist; Treasury fills FRED's one-day lag
    tsy = bronze.parse_treasury(TSY, "10 Yr")  # one row: DGS10 on 2026-12-09
    assert tsy.iloc[0].to_dict() == {"series": "DGS10", "date": D(2026, 12, 9), "value": 4.92}  # parsed
    fred = pd.DataFrame({"series": ["DGS10"], "date": [D(2026, 12, 8)], "value": [5.01]})  # FRED stops a day earlier
    out = silver.build_series(pd.DataFrame(columns=["symbol", "date", "close"]), fred, tsy)  # merge
    assert out["value"].tolist() == [5.01, 4.92]  # both days, one value each
    clash = pd.DataFrame({"series": ["DGS10"], "date": [D(2026, 12, 9)], "value": [9.99]})  # FRED has the day too
    assert silver.build_series(pd.DataFrame(columns=["symbol", "date", "close"]), clash, tsy)["value"].tolist() == [9.99]


def test_incomplete_file_is_not_cached(tmp_path, monkeypatch):  # a file missing the run's day is asked for again
    calls = []  # count downloads
    monkeypatch.setitem(bronze.DAILY, "treasury", (lambda k, s, e: calls.append(k) or TSY, bronze.parse_treasury,
                                                   bronze.FRED_SCHEMA, "series"))  # fake Treasury (ends 12-09)
    monkeypatch.setattr(bronze, "PAUSE_SECONDS", 0)  # no waiting
    cat = get_catalog(tmp_path / "store")  # throwaway catalog
    args = ("treasury", "10 Yr", "2026-12-01", "2026-12-10", cat, tmp_path / "raw")  # asks up to 12-10
    assert bronze.ingest_chunk(*args, keep_partial=False) == 1  # loads the row it has
    assert bronze.ingest_chunk(*args, keep_partial=False) == 0  # rerun: same bytes, nothing new
    assert len(calls) == 2  # but it did ask again, because 12-10 was missing


def test_score_flags_breaches_and_waits_for_outcomes(tmp_live):  # forecast as_of -> next trading day's loss
    seal(tmp_live, "2026-12-07", 100.0)  # forecast for 12-08
    seal(tmp_live, "2026-12-08", 100.0)  # forecast for 12-09
    seal(tmp_live, "2026-12-09", 100.0)  # forecast for 12-10 (not known yet)
    days = pd.Index([D(2026, 12, d) for d in (7, 8, 9)])  # trading days so far
    loss = pd.Series({D(2026, 12, 8): 50.0, D(2026, 12, 9): 150.0})  # live losses (post-lock only)
    s = live.score(loss, days)  # score
    assert s["date"].tolist() == [D(2026, 12, 8), D(2026, 12, 9)]  # the 12-09 forecast waits
    assert s["breach"].tolist() == [False, True]  # 150 > 100 is a breach


def test_score_refuses_locked_target(tmp_live):  # a forecast whose target is locked is never scored
    seal(tmp_live, "2026-11-26", 100.0)  # targets 11-27, inside the lock
    days = pd.Index([D(2026, 11, 26), D(2026, 11, 27)])  # calendar
    with pytest.raises(ValueError, match="locked window"):  # the guard fires
        live.score(pd.Series({D(2026, 11, 27): 1.0}), days)  # refused


def test_late_run_cannot_seal():  # a missed 07:00 run that starts after the open must not make a "forecast"
    def at(*a): return dt.datetime(*a, tzinfo=live.IST)  # India time
    assert live.in_time(D(2026, 12, 22), at(2026, 12, 23, 7, 0))  # Wednesday morning, before the open
    assert not live.in_time(D(2026, 12, 22), at(2026, 12, 23, 9, 15))  # trading has started
    assert not live.in_time(D(2026, 12, 22), at(2026, 12, 23, 19, 20))  # Wednesday evening
    assert live.in_time(D(2026, 12, 24), at(2026, 12, 26, 12, 0))  # Christmas and the weekend: next open is Monday


def test_missed_run_is_detected(tmp_live):  # the self-check that the schedule ran
    seal(tmp_live, "2026-12-07", 1.0)  # Monday sealed, Tuesday missing
    assert "2026-12-08" in live.missed(D(2026, 12, 9))  # Wednesday's run notices Tuesday
    seal(tmp_live, "2026-12-08", 1.0)  # now Tuesday exists
    assert live.missed(D(2026, 12, 9)) is None  # all good


def test_alert_without_token_is_logged(tmp_path, monkeypatch):  # no GH_TOKEN -> local log, never silent
    monkeypatch.delenv("GH_TOKEN", raising=False)  # no token
    monkeypatch.setattr(alerts, "LOCAL_DIR", tmp_path)  # log in a temp folder
    assert alerts.open_issue("t", "b") == "logged"  # reported how
    assert "t\nb" in (tmp_path / "alerts.log").read_text(encoding="utf-8")  # and written


def test_broken_source_alerts_and_seals_nothing(tmp_live, tmp_path, monkeypatch):  # Phase 7 "done when"
    def broken(source, key, *a, **k):  # every Yahoo download fails
        if source == "yahoo":  # the deliberately broken source
            raise ConnectionError("simulated outage")  # what a dead source looks like
        return 0  # others: nothing new

    sent = []  # alerts raised
    monkeypatch.setattr(bronze, "ingest_chunk", broken)  # break it
    monkeypatch.setattr(live, "WAITS", (0, 0, 0))  # retry without waiting
    monkeypatch.setattr(alerts, "open_issue", lambda title, body: sent.append(title) or "opened")  # capture
    out = live.run(D(2026, 12, 10), get_catalog(tmp_path / "store"))  # Thursday run for Wednesday
    assert out["status"] == "failed" and sent == ["Daily run failed for 2026-12-09"]  # one issue
    assert "simulated outage" in out["problems"][0]  # says why
    assert not list((tmp_live / "forecasts").glob("*.json"))  # and no forecast was sealed


def test_holiday_run_does_nothing(tmp_live):  # both markets shut: no fetch, no forecast, no alert
    assert live.run(D(2026, 12, 26))["status"] == "holiday"  # Saturday run for Christmas Friday


def test_record_counts_breaches(tmp_live, tmp_path):  # the weekly live track record
    pd.DataFrame({"as_of": ["a", "b"], "date": ["x", "y"], "method": ["M4", "M4"], "var_99": [1, 1], "es_975": [1, 1],
                  "var_975": [1, 1], "loss": [0, 2], "breach": [False, True]}).to_csv(live.SCORES, index=False)  # 2 days
    tab = live.record(tmp_path / "rec.md")  # build
    assert tab.iloc[0][["days", "breaches", "zone"]].tolist() == [2, 1, "green"]  # counts
    assert "| M4 | 2 | 1 (0.02)" in (tmp_path / "rec.md").read_text(encoding="utf-8")  # written
