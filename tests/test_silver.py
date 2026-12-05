"""Tests for silver: NSE files, adjustments, calendar, FX, checks and time travel (no network needed)."""  # what

import datetime as dt  # dates

import pandas as pd  # tables

from canary import nse, quality, silver  # modules under test
from canary.catalog import get_catalog  # a catalog in a temp folder

D = dt.date  # short name for dates

OLD_FILE = ("SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,LAST,PREVCLOSE,TOTTRDQTY,TOTTRDVAL,TIMESTAMP,TOTALTRADES,ISIN,\n"
            "NIFTYBEES,EQ,250,252,249,251,251,250,1000,251000,05-JUL-2024,10,INF204KB14I2,\n")  # old format, Fri
UDIFF_FILE = ("TradDt,BizDt,Sgmt,Src,FinInstrmTp,FinInstrmId,ISIN,TckrSymb,SctySrs,OpnPric,HghPric,LwPric,ClsPric,"
              "TtlTradgVol\n2024-07-08,2024-07-08,CM,NSE,STK,1,INF204KB14I2,NIFTYBEES,EQ,251,253,250,252,900\n")  # Mon


def test_bhavcopy_formats_join_without_gap(tmp_path):  # the 8 Jul 2024 format change
    (tmp_path / "cm05JUL2024bhav.csv").write_text(OLD_FILE)  # last old-format day
    (tmp_path / "BhavCopy_NSE_CM_0_0_0_20240708_F_0000.csv").write_text(UDIFF_FILE)  # first UDiFF day
    df = nse.load_bhavcopies(tmp_path)  # read both
    assert list(df["date"]) == [D(2024, 7, 5), D(2024, 7, 8)] and list(df["close"]) == [251, 252]  # one series
    assert set(df["symbol"]) == {"NIFTYBEES"}  # same symbol name in both eras


def test_action_ratios():  # NSE text -> share multiplier
    assert nse.action_ratio("Bonus 1:1") == 2  # 1 new for every 1 held
    assert nse.action_ratio("Face Value Split (Sub-Division) - From Rs 10/- Per Share To Re 1/- Per Share") == 10
    assert nse.action_ratio("Dividend - Rs 5 Per Share") is None  # no change in share count


def test_known_split_gives_smooth_series():  # a 1:10 split must not look like a 90% crash
    close = pd.Series([1000.0, 1010.0, 101.0, 102.0], index=pd.to_datetime(["2024-01-01", "2024-01-02",
                                                                              "2024-01-03", "2024-01-04"]))
    adj = nse.adjust_for_actions(close, pd.Series({pd.Timestamp("2024-01-03"): 10.0}))  # split on 3 Jan
    assert adj.pct_change().abs().max() < 0.02  # smooth: no day moves more than 2%


def test_fx_is_inr_per_usd():  # ADR 0012: USD/INR = (INR per EUR) / (USD per EUR)
    ecb = pd.DataFrame({"currency": ["INR", "USD"], "date": [D(2024, 1, 2)] * 2, "value": [90.0, 1.08]})
    assert abs(silver.build_fx(ecb)["usdinr"].iloc[0] - 90 / 1.08) < 1e-9  # 83.33 rupees per dollar


def _yahoo(rows):  # tiny bronze-like Yahoo table
    return pd.DataFrame(rows, columns=["symbol", "date", "close", "adj_close"])  # only the columns silver uses


def test_prices_union_calendar_and_inr():  # holidays carried forward, USD converted, bad price rejected
    yahoo = _yahoo([("IN", D(2024, 1, 1), 100, 100), ("IN", D(2024, 1, 3), 102, 102), ("IN", D(2024, 1, 4), 10, 10),
                    ("US", D(2024, 1, 2), 50, 50), ("US", D(2024, 1, 3), 51, 51)])  # IN shut 2 Jan; 10 is bad
    fx = pd.DataFrame({"date": [D(2024, 1, 1)], "usdinr": [80.0]})  # one rate, carried forward
    prices, rejects = silver.build_prices(yahoo, fx, {"IN": "INR", "US": "USD"})  # build
    india = prices[prices["symbol"] == "IN"].set_index("date")  # Indian rows
    assert india.loc[D(2024, 1, 2), "is_carried_forward"] and india.loc[D(2024, 1, 2), "adj_close_inr"] == 100  # holiday
    assert india.loc[D(2024, 1, 4), "adj_close_inr"] == 102  # bad price dropped, last good one carried
    assert list(rejects["adj_close"]) == [10]  # and recorded
    assert prices[prices["symbol"] == "US"]["adj_close_inr"].tolist() == [4000, 4080, 4080]  # $50, $51, then 51 carried to 4 Jan


def test_checks_catch_duplicates():  # a duplicate instrument-day must fail the price suite
    prices = pd.DataFrame({"symbol": ["A", "A"], "date": [D(2024, 1, 1)] * 2, "adj_close_inr": [1.0, 1.0]})
    fx = pd.DataFrame({"date": [D(2024, 1, 1)], "usdinr": [83.0]})  # fine
    series = pd.DataFrame({"series": ["DGS10", "VIXCLS", "^INDIAVIX"], "date": [D(2024, 1, 1)] * 3,
                           "value": [4.0, 15.0, 14.0]})  # fine
    checks = {c["table"]: c["failed"] for c in quality.check_silver(prices, fx, series)}  # run all suites
    assert checks["prices"] == ["expect_compound_columns_to_be_unique"] and not checks["fx"]  # only the duplicate


def test_cross_check_flags_big_gaps():  # over 0.5% apart -> a mismatch row
    fx = pd.DataFrame({"date": [D(2024, 1, 1), D(2024, 1, 2)], "usdinr": [83.0, 83.0]})  # ECB
    yahoo = _yahoo([("INR=X", D(2024, 1, 1), 83.1, 83.1), ("INR=X", D(2024, 1, 2), 85.0, 85.0)])  # 0.1%, 2.4%
    out, compared = silver.cross_check(fx, yahoo)  # compare
    assert compared == 2 and list(out["date"]) == [D(2024, 1, 2)]  # only the big gap


def test_old_snapshot_returns_old_data(tmp_path):  # time travel: an as-of query sees exactly the old rows
    catalog = get_catalog(tmp_path / "store")  # a throwaway catalog
    silver._write(catalog, "silver.fx", pd.DataFrame({"date": [D(2024, 1, 1)], "usdinr": [83.0]}))  # version 1
    table = catalog.load_table("silver.fx")  # the table
    old = table.current_snapshot().snapshot_id  # remember version 1
    silver._write(catalog, "silver.fx", pd.DataFrame({"date": [D(2024, 1, 2)], "usdinr": [84.0]}))  # version 2
    table = catalog.load_table("silver.fx")  # reload to see version 2
    assert table.scan().to_pandas()["usdinr"].tolist() == [84.0]  # today: only version 2
    assert table.scan(snapshot_id=old).to_pandas()["usdinr"].tolist() == [83.0]  # as of version 1: exactly the old
