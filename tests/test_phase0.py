"""Tests for Phase 0 code: the lock guard and the kill-shot maths."""  # what this file does

import datetime as dt  # dates

import numpy as np  # random numbers
import pandas as pd  # time series
import pytest  # test runner

from canary.config import assert_before_lock  # the locked-window guard
from canary.killshot import drop_bad_prices, hs_var, kupiec, portfolio_losses, traffic_light  # the maths under test


def test_bad_price_spike_is_dropped():  # the real Dec 2019 Yahoo error: two days 10x too low
    prices = pd.Series([129.0, 129.3, 13.0, 13.03, 129.9, 130.1])  # good, good, bad, bad, good, good
    clean, dropped = drop_bad_prices(prices)  # apply the 25% rule
    assert dropped == 2 and list(clean) == [129.0, 129.3, 129.9, 130.1]  # only the two bad days go


def test_lock_guard_blocks_locked_days():  # 2025 dates must be refused
    with pytest.raises(ValueError):  # we expect an error
        assert_before_lock(dt.date(2025, 1, 1))  # first locked day


def test_lock_guard_allows_last_open_day():  # 31 Dec 2024 is still allowed
    assert_before_lock(dt.date(2024, 12, 31))  # must not raise


def test_var_does_not_peek_at_today():  # changing today's loss must not change today's VaR
    losses = pd.Series(np.random.default_rng(0).normal(size=400))  # fake losses
    before = hs_var(losses).iloc[-1]  # VaR for the last day
    losses.iloc[-1] = 1e9  # make the last day's loss enormous
    assert hs_var(losses).iloc[-1] == before  # VaR for that day is unchanged


def test_kupiec_exact_rate_is_not_rejected():  # 10 breaches in 1000 days is exactly 1%
    lr, p = kupiec(10, 1000)  # run the test
    assert lr == pytest.approx(0.0) and p == pytest.approx(1.0)  # no evidence against the model


def test_kupiec_too_many_breaches_is_rejected():  # 30 breaches in 1000 days is 3%
    assert kupiec(30, 1000)[1] < 0.01  # p-value is tiny


@pytest.mark.parametrize("n,zone", [(4, "green"), (5, "yellow"), (9, "yellow"), (10, "red")])  # Basel boundaries
def test_traffic_light_boundaries(n, zone):  # each boundary maps to the right zone
    assert traffic_light(n) == zone  # check it


def test_flat_prices_give_zero_losses():  # nothing moves -> no profit, no loss
    days = pd.bdate_range("2024-01-01", periods=5)  # five weekdays
    flat = pd.Series(100.0, index=days)  # a constant price
    assert (portfolio_losses(flat, flat, flat) == 0).all()  # every loss is zero


def test_fx_move_alone_changes_us_leg():  # rupee weakens 1% -> the US half gains 1% in INR
    days = pd.bdate_range("2024-01-01", periods=2)  # two weekdays
    flat = pd.Series(100.0, index=days)  # prices do not move
    fx = pd.Series([80.0, 80.8], index=days)  # USD/INR rises 1%
    loss = portfolio_losses(flat, flat, fx).iloc[0]  # the one daily loss
    assert loss == pytest.approx(-0.5 * 0.01 * 100 * 10**7)  # gain of 0.5% of INR 100 crore, shown as a negative loss
