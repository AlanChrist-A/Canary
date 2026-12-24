"""Phase 3 tests: bond pricer vs textbook examples, rebalancing, delisting, bond bucket and P&L."""  # what this file tests

import datetime as dt  # dates

import pandas as pd  # tables
import pytest  # test runner

from canary import bond, portfolio  # code under test

# five trading days across a month end
D = [dt.date(2024, 1, 2), dt.date(2024, 1, 3), dt.date(2024, 1, 4), dt.date(2024, 2, 1), dt.date(2024, 2, 2)]


def test_price_matches_textbook():  # Fabozzi: 20-year 10% coupon bond yielding 11% costs $919.77 per $1,000
    assert bond.price(11, 10, 20) == pytest.approx(91.977, abs=0.001)  # per 100 face


def test_duration_matches_textbook():  # 5-year 10% annual-coupon bond at a 10% yield: Macaulay duration 4.17 years
    assert bond.macaulay_duration(10, 10, 5, freq=1) == pytest.approx(4.1699, abs=1e-4)


def test_duration_and_convexity_match_bumps():  # formulas agree with re-pricing at nearby yields
    y, h = 4.0, 0.01  # 4% yield, bump by 0.01%
    p0, up, dn = bond.price(y, y, 10), bond.price(y + h, y, 10), bond.price(y - h, y, 10)  # three prices
    assert p0 == pytest.approx(100)  # coupon = yield -> par
    # the formula equals the slope between the two bumps
    assert bond.modified_duration(y, y, 10) == pytest.approx((dn - up) / (2 * p0 * h / 100), rel=1e-4)
    # the formula equals the curve between them
    assert bond.convexity(y, y, 10) == pytest.approx((up + dn - 2 * p0) / (p0 * (h / 100) ** 2), rel=1e-3)


def test_unchanged_yield_earns_only_the_coupon():  # no yield move -> return is one day of interest
    assert bond.daily_return(4.0, 4.0, 1) == pytest.approx(0.04 / 365)


def test_yield_rise_loses_about_duration():  # +1bp on a 10-year loses about 8bp (duration ~8)
    loss = bond.daily_return(4.0, 4.01, 0)  # same day, yield up 0.01%
    assert loss == pytest.approx(-bond.modified_duration(4.0, 4.0, 10) * 0.0001, rel=0.01)


def _wide(**cols) -> pd.DataFrame:  # a small INR price table on D
    df = pd.DataFrame(cols, index=pd.Index(D, name="date"))  # one column per holding
    df["CASH"] = 1.0  # cash never moves
    return df  # prices


def test_rebalance_days_are_first_trading_day_of_month():
    assert portfolio.rebalance_days(pd.Index(D), D[0]) == [D[0], D[3]]  # 2 Jan and 1 Feb


def test_positions_and_pnl_add_up():  # P&L uses yesterday's units; total P&L = change in fund value
    wide = _wide(A=[10, 11, 12, 12, 13.0], B=[100, 100, 90, 80, 80.0])  # two assets
    pos = portfolio.build_positions(wide, [D[0], D[3]], {"A": 0.5, "B": 0.5}, 1000.0, {}, {}, {})
    first = pos[pos["rebalance_date"] == D[0]].set_index("symbol")["units"]  # units bought on day one
    assert first.to_dict() == {"A": 50.0, "B": 5.0}  # 500 / 10 and 500 / 100
    pnl = portfolio.hypothetical_pnl(wide, pos)  # daily P&L per holding
    day = pnl.groupby("date")["pnl_inr"].sum()  # fund P&L per day
    assert day[D[1]] == pytest.approx(50 * 1)  # A up 1 x 50 units, B flat
    nav_feb = 50 * 12 + 5 * 80  # value at the 1 Feb close, before rebalancing = 1000
    assert pos[pos["rebalance_date"] == D[3]]["nav_inr"].iloc[0] == pytest.approx(nav_feb)
    nav_end = nav_feb / 2 / 12 * 13 + nav_feb / 2  # after rebalance: A up 12 -> 13, B flat
    assert day.sum() == pytest.approx(nav_end - 1000)  # nothing lost or invented


def test_delisted_stock_moves_to_etf():  # no real trade for >10 days -> its weight goes to the ETF
    wide = _wide(S=[5, 5, 5, 5, 5.0], ETF=[10, 10, 10, 10, 10.0])  # S's price is just carried forward
    tgt = portfolio.targets({"S": 0.2, "ETF": 0.8}, wide, {"S": D[0]}, D[3], {"INR": "ETF"}, {"S": "INR"})
    assert tgt == {"ETF": pytest.approx(1.0)}  # all in the ETF on 1 Feb


def test_bond_bucket_is_cash_until_data_exists(monkeypatch):  # cash, then the ETF, then your index when you add it
    monkeypatch.setattr(portfolio, "MIN_HISTORY", 0)  # any price is enough here
    nan = float("nan")  # missing price
    wide = _wide(**{"LTGILTBEES.NS": [nan, nan, nan, 20, 20.0]})  # ETF starts in Feb
    assert portfolio.targets({"GSEC": 1.0}, wide, {}, D[0], {}, {}) == {"CASH": 1.0}  # Jan: no data
    assert portfolio.targets({"GSEC": 1.0}, wide, {}, D[3], {}, {}) == {"LTGILTBEES.NS": 1.0}  # Feb: ETF
    wide["GSEC_INDEX"] = 2000.0  # your index CSV arrived
    assert portfolio.targets({"GSEC": 1.0}, wide, {}, D[3], {}, {}) == {"GSEC_INDEX": 1.0}  # real index wins


def test_bond_waits_for_history(monkeypatch):  # ADR 0016: no purchase until the risk methods can see enough past
    monkeypatch.setattr(portfolio, "MIN_HISTORY", 1)  # need 1 return = 2 prices
    wide = _wide(**{"LTGILTBEES.NS": [float("nan"), float("nan"), float("nan"), 20, 20.0]})  # ETF starts in Feb
    assert portfolio.targets({"GSEC": 1.0}, wide, {}, D[3], {}, {}) == {"CASH": 1.0}  # first price: still cash
    assert portfolio.targets({"GSEC": 1.0}, wide, {}, D[4], {}, {}) == {"LTGILTBEES.NS": 1.0}  # one return: buy


def test_load_gsec_reads_index_csv(tmp_path):  # niftyindices-style export
    (tmp_path / "gsec.csv").write_text("Date,Total Returns Index\n03-Jan-2011,1000\n04-Jan-2011,1000.5\n")
    s = portfolio.load_gsec(tmp_path)  # read the folder
    assert s.to_dict() == {dt.date(2011, 1, 3): 1000.0, dt.date(2011, 1, 4): 1000.5}
