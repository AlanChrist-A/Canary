"""Phase 11: crisis replay and shock maths, checked against numbers worked out by hand."""  # what is tested

import datetime as dt  # dates

import pandas as pd  # tables
import pytest  # approximate comparisons

from canary import bond, shock, stress  # the modules under test

DAYS = [dt.date(2020, 1, d) for d in (1, 2, 3)]  # three closes


def test_replay_by_hand():  # 100 in A (-10%, then +10%), 50 in B (no price)
    prices = pd.DataFrame({"A": [100.0, 90.0, 99.0]}, index=DAYS)  # B did not exist
    r = stress.replay(pd.Series({"A": 100.0, "B": 50.0}), prices, DAYS[0], DAYS[2])  # tonight's fund
    assert r["daily"].tolist() == pytest.approx([10.0, -10.0])  # each day hits tonight's values
    assert r["path"].tolist() == pytest.approx([0.0, -10.0, -1.0])  # holdings kept: -10% then +10% = -1%
    assert r["still"] == ["B"]  # reported, not hidden


def test_replay_refuses_a_gap():  # a price that vanishes mid-crisis is a data bug
    prices = pd.DataFrame({"A": [100.0, None, 99.0]}, index=DAYS)  # a hole
    with pytest.raises(ValueError, match="missing prices"):  # must stop
        stress.replay(pd.Series({"A": 1.0}), prices, DAYS[0], DAYS[2])


def test_shock_by_hand():  # each block on its own, then together
    s = {"india_eq_inr": 100.0, "india_beta": 1.1, "us_eq_inr": 50.0, "us_beta": 1.0, "ust_inr": 20.0,
         "ust_duration": 8.0, "ust_convexity": 0.0, "gsec_inr": 10.0}  # simple numbers
    assert shock.pnl(s)["Total"] == 0  # no shock, no P&L
    p = shock.pnl(s, nifty=-0.10, sp500=-0.20, usdinr=0.10, us10y_bp=100, gsec=-0.05)  # everything at once
    assert p["India stocks"] == pytest.approx(-11.0)  # 100 x 1.1 x -10%
    assert p["US stocks"] == pytest.approx(50 * (0.8 * 1.1 - 1))  # -20% in dollars, +10% from the rupee
    assert p["US 10-year"] == pytest.approx(20 * (0.92 * 1.1 - 1))  # -8% in dollars, +10% from the rupee
    assert p["India bond"] == pytest.approx(-0.5)  # 10 x -5%
    assert p["Total"] == pytest.approx(sum(v for k, v in p.items() if k != "Total"))  # blocks add up


def test_shock_bond_matches_full_repricing():  # duration + convexity vs the real bond price, 200 bp
    s = {"india_eq_inr": 0, "india_beta": 1, "us_eq_inr": 0, "us_beta": 1, "gsec_inr": 0, "ust_inr": 100.0,
         "ust_duration": bond.modified_duration(4, 4, 10), "ust_convexity": bond.convexity(4, 4, 10)}  # a 4% par bond
    assert shock.pnl(s, us10y_bp=200)["Total"] == pytest.approx(bond.price(6, 4, 10) - 100, abs=0.2)  # within 0.2%


def test_beta_by_hand():  # a stock that always moves twice the index has beta 2
    idx = pd.Series([100, 101, 99, 102, 100.0])  # index prices
    r = idx.pct_change().fillna(0)  # its returns
    prices = pd.DataFrame({"NIFTYBEES.NS": idx, "X": 100 * (1 + 2 * r).cumprod(), "SPY": idx})  # X = 2 x index
    b = stress.betas(prices, pd.Series({"NIFTYBEES.NS": 50.0, "X": 50.0, "SPY": 1.0}),
                     {"NIFTYBEES.NS": "INR", "X": "INR", "SPY": "USD"})  # half index, half X
    assert b["INR"] == pytest.approx((100.0, 1.5))  # average of 1 and 2
