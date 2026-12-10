"""Phase 6 tests: each backtest test against a published table or a hand-worked sum, the walk-forward engine, the lock guard."""

import datetime as dt  # dates

import numpy as np  # arrays
import pandas as pd  # tables
import pytest  # test runner
from scipy import stats  # reference distributions

from canary.backtest import stats as bt  # tests under test
from canary.backtest import walk  # engine under test
from canary.risk import methods as m  # for the refit rule

# ---- Basel traffic light: Basel Committee (1996) supervisory framework, table for 250 days at 99% ----
BASEL_1996 = [8.11, 28.58, 54.32, 75.81, 89.22, 95.88, 98.63, 99.60, 99.89, 99.97, 99.99]  # cumulative %, 0..10 breaches


@pytest.mark.parametrize("x", range(11))  # every row of the table
def test_basel_table(x):  # our binomial matches the printed cumulative probability
    assert 100 * bt.basel_cum_prob(x) == pytest.approx(BASEL_1996[x], abs=0.006)  # table is rounded to 2 decimals


def test_traffic_light_zones():  # green 0-4, yellow 5-9, red 10+
    assert [bt.traffic_light(x) for x in (0, 4, 5, 9, 10, 15)] == ["green", "green", "yellow", "yellow", "red", "red"]


# ---- Kupiec (1995) non-rejection regions at 5%, p = 1%, as printed in Jorion's "Value at Risk" ----
@pytest.mark.parametrize("t, lo, hi", [(510, 2, 10), (1000, 5, 16)])  # "1 < N < 11", "4 < N < 17"
def test_kupiec_regions(t, lo, hi):  # inside the region: not rejected; one step outside: rejected
    assert all(bt.kupiec(x, t)[1] >= 0.05 for x in range(lo, hi + 1))  # every count in the region passes
    assert bt.kupiec(lo - 1, t)[1] < 0.05 and bt.kupiec(hi + 1, t)[1] < 0.05  # the counts just outside fail


def test_kupiec_255_upper():  # the 255-day row prints "N < 7"
    assert bt.kupiec(6, 255)[1] >= 0.05 and bt.kupiec(7, 255)[1] < 0.05  # 6 passes, 7 fails


def test_kupiec_hand():  # x = 0: LR = -2 T ln(1 - p), worked by hand
    assert bt.kupiec(0, 255)[0] == pytest.approx(-2 * 255 * np.log(0.99))  # 5.125


# ---- Christoffersen (1998): hand-worked transition counts ----
def test_christoffersen_no_clustering():  # equal chances after quiet and breach days -> LR = 0
    out = bt.christoffersen(np.array([0, 0, 1, 1, 0, 0, 0, 1, 0, 0]))  # n00=4 n01=2 n10=2 n11=1
    assert out["n"] == (4, 2, 2, 1) and out["lr_ind"] == pytest.approx(0, abs=1e-12)  # 1/3 = 1/3


def test_christoffersen_cluster_hand():  # n00=5 n01=1 n10=1 n11=2, worked by hand
    out = bt.christoffersen(np.array([0, 0, 0, 0, 1, 1, 1, 0, 0, 0]))  # three breaches in a row
    ll_one = 6 * np.log(2 / 3) + 3 * np.log(1 / 3)  # one shared chance, pi = 3/9
    ll_two = 5 * np.log(5 / 6) + np.log(1 / 6) + np.log(1 / 3) + 2 * np.log(2 / 3)  # pi01 = 1/6, pi11 = 2/3
    assert out["n"] == (5, 1, 1, 2) and out["lr_ind"] == pytest.approx(-2 * (ll_one - ll_two))  # 2.2314
    assert out["lr_cc"] == pytest.approx(out["lr_ind"] + bt.kupiec(3, 10)[0])  # cc = pof + ind


def test_christoffersen_no_breaches():  # 0 log 0 = 0: no breaches is not an error
    out = bt.christoffersen(np.zeros(250))  # a quiet year
    assert out["lr_ind"] == 0 and out["p_ind"] == 1  # nothing to cluster


# ---- Acerbi and Szekely (2014): Z2's 5% critical value at 97.5% is about -0.70 ----
def test_z2_critical_value():  # simulate Z2 when ES is exactly right
    rng = np.random.default_rng(42)  # fixed seed
    nu, q = 5, stats.t.ppf(0.975, 5)  # Student-t(5) losses, true VaR 97.5%
    es = (nu + q**2) / (nu - 1) * stats.t.pdf(q, nu) / 0.025  # true ES 97.5% of a t(5)
    loss = rng.standard_t(nu, size=(20_000, 250))  # 20,000 years of 250 days
    z = np.array([bt.z2(x, q, es) for x in loss])  # Z2 for each year
    assert z.mean() == pytest.approx(0, abs=0.03)  # unbiased when ES is right
    assert np.quantile(z, 0.05) == pytest.approx(bt.Z2_CRIT, abs=0.07)  # published -0.70


def test_z2_hand():  # two tail days in 4: 1 - (3/1.5 + 2/1.5) / (4 x 0.025)
    assert bt.z2(np.array([3.0, 0.5, 2.0, -1.0]), 1.0, 1.5) == pytest.approx(1 - (5 / 1.5) / 0.1)  # -32.33


# ---- FZ0 (Patton, Ziegel and Chen 2019) ----
def test_fz0_hand():  # loss 2, VaR 1, ES 1.5: 1/(0.025 x 1.5) + 1/1.5 + ln 1.5 - 1
    assert bt.fz0(np.array([2.0]), 1.0, 1.5)[0] == pytest.approx(1 / 0.0375 + 1 / 1.5 + np.log(1.5) - 1)  # 26.739


def test_fz0_lowest_at_truth():  # a consistent score: the true VaR/ES beat nearby wrong ones
    loss = np.random.default_rng(42).standard_normal(400_000)  # standard normal losses
    v, e = stats.norm.ppf(0.975), stats.norm.pdf(stats.norm.ppf(0.975)) / 0.025  # true VaR, ES at 97.5%
    best = bt.fz0(loss, v, e).mean()  # score of the truth
    for dv, de in [(0.9, 1), (1.1, 1), (1, 0.9), (1, 1.1)]:  # 10% off either way
        assert bt.fz0(loss, v * dv, e * de).mean() > best  # always worse


# ---- Diebold-Mariano with Newey-West (Bartlett) variance, worked by hand ----
def test_nw_lag():  # floor(4 (T/100)^(2/9))
    assert (bt.nw_lag(5), bt.nw_lag(100), bt.nw_lag(3000)) == (2, 4, 8)  # 2.05, 4, 8.52


def test_dm_hand():  # d = 1..5: mean 3, gamma = 2, 0.8, -0.2, lag 2
    lrv = 2 + 2 * (2 / 3) * 0.8 + 2 * (1 / 3) * (-0.2)  # 2.9333
    dm, p = bt.diebold_mariano(np.array([1.0, 2, 3, 4, 5]))  # the code
    assert dm == pytest.approx(3 / np.sqrt(lrv / 5)) and p == pytest.approx(2 * stats.norm.sf(dm))  # 3.9167


def test_holm_hand():  # sorted 0.005, 0.01, 0.03, 0.04 x 4, 3, 2, 1 -> 0.02, 0.03, 0.06, 0.06 (kept rising)
    assert bt.holm([0.01, 0.04, 0.03, 0.005]) == pytest.approx([0.03, 0.06, 0.06, 0.02])  # back in input order


# ---- the walk-forward engine on a small fake fund ----
def _fund(n: int = 40) -> tuple:  # fake returns, units, prices and loss
    days = pd.bdate_range("2024-10-01", periods=n).date  # business days
    rng = np.random.default_rng(3)  # fixed seed
    prices = pd.DataFrame(100 * np.cumprod(1 + 0.01 * rng.standard_normal((n, 2)), axis=0),
                          index=pd.Index(days, name="date"), columns=["A", "B"])  # two assets
    returns = prices.pct_change()  # simple returns
    units = pd.DataFrame({"A": [10.0], "B": [5.0]}, index=[days[0]])  # one purchase on day one
    loss = -(prices.diff() * units.iloc[0]).sum(axis=1).iloc[1:]  # yesterday's units x today's move
    return returns, units, prices, loss  # what walk() needs


def test_walk_no_look_ahead():  # every method sees only data up to the close before the forecast day
    returns, units, prices, loss = _fund()  # fake fund
    seen = []  # what the fake method saw

    def spy(as_of, pos, hist):  # a fake method that records its inputs
        seen.append((as_of, hist.index.max()))  # forecast day's eve, newest row it got
        return {"var_99": 1.0, "es_975": 1.0, "var_975": 1.0, "details": {}}  # any numbers

    fc = walk.walk({"spy": spy}, returns, units, prices, loss, loss.index[5], loss.index[-1])  # walk the fake fund
    assert all(a == h for a, h in seen)  # the newest row is the as-of day itself
    assert (fc["as_of"] < fc["date"]).all()  # forecast made before the day it is for
    assert (fc["loss"].to_numpy() == loss.loc[fc["date"]].to_numpy()).all()  # outcome is that day's real loss


def test_values_match_pnl():  # value x return of the as-of holdings = the next day's P&L
    returns, units, prices, loss = _fund()  # fake fund
    a, t = loss.index[9], loss.index[10]  # eve, day
    assert -(walk.values_at(a, units, prices) * returns.loc[t]).sum() == pytest.approx(loss[t])  # same maths


def test_walk_refuses_locked_dates():  # the lock guard blocks any 2025 day
    returns, units, prices, loss = _fund()  # fake fund
    with pytest.raises(ValueError, match="locked window"):  # must refuse
        walk.walk({}, returns, units, prices, loss, dt.date(2024, 12, 1), dt.date(2025, 1, 2))  # end in 2025


def test_refit_day_waits_for_500_days():  # ADR 0016: first day of the month that has 500 days of returns
    days = pd.bdate_range(end="2020-06-30", periods=520).date  # 2020-06-01 has only 499 rows before 22 June days
    hist = pd.DataFrame(np.random.default_rng(1).standard_normal((520, 2)) * 0.01,
                        index=pd.Index(days, name="date"), columns=["A", "B"])  # fake returns
    _, refit = m._refit_df(dt.date(2020, 6, 30), pd.Series([1e8, 1e8], index=["A", "B"]), hist)  # the rule
    assert refit == dt.date(2020, 6, 2)  # skipped 2020-06-01 (499 days), took the next day (500)


def test_gate_and_verdict():  # a too-small VaR fails the gate; the good method wins
    rng = np.random.default_rng(42)  # fixed seed
    loss = rng.standard_normal(3000)  # standard normal losses
    days = pd.bdate_range("2013-01-01", periods=3000).date  # 3,000 days
    good = {"var_99": stats.norm.ppf(0.99), "var_975": stats.norm.ppf(0.975),  # the true numbers
            "es_975": stats.norm.pdf(stats.norm.ppf(0.975)) / 0.025}  # true ES
    bad = {k: v * 0.6 for k, v in good.items()}  # 40% too small
    fc = pd.concat([pd.DataFrame({"method": n, "as_of": days, "date": days, "loss": loss, **f})  # both methods
                    for n, f in [("good", good), ("bad", bad)]])  # long table
    tab, _, verdict = walk.score(fc)  # the rule
    assert bool(tab.loc["good", "gate"]) and not bool(tab.loc["bad", "gate"])  # good passes, bad fails
    assert verdict["winner"] == "good" and verdict["dm"].empty  # no other passer to compare with
