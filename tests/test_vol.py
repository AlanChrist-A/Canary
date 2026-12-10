"""Phase 8 tests: no leakage in the LightGBM features, GARCH sanity, the M5 plug-in and the keep-ML rule."""

import numpy as np  # arrays
import pandas as pd  # tables
import pytest  # test runner

from canary import vol  # module under test

DAYS = pd.bdate_range("2011-01-03", periods=700)  # synthetic business days (before the locked window)


@pytest.fixture
def data():  # two assets with changing volatility, US and India VIX, tonight's holdings
    rng = np.random.default_rng(7)  # fixed seed
    s = 0.01 * (1 + 0.5 * np.sin(np.arange(len(DAYS)) / 40))[:, None]  # volatility that rises and falls
    h = pd.DataFrame(rng.standard_normal((len(DAYS), 2)) * s, index=DAYS.date, columns=["A", "B"])  # returns
    us = pd.Series(20 + rng.standard_normal(len(DAYS)), index=DAYS)  # US VIX
    iv = pd.Series(18 + rng.standard_normal(len(DAYS)), index=DAYS)  # India VIX
    return h, us, iv, pd.Series({"A": 6e8, "B": 4e8})  # 60/40 in rupees


def test_features_known_by_close(data):  # adding day T never changes the row for day T-1
    h, us, iv, pos = data  # inputs
    r = vol.port_returns(h.index[-1], pos, h)  # full return series
    short = vol.features(r.iloc[:-1], us, iv).iloc[-1]  # T-1's row before T is known
    full = vol.features(r, us, iv).iloc[-2]  # T-1's row after T is added
    pd.testing.assert_series_equal(short, full)  # identical


def test_us_vix_lagged(data):  # US VIX closes after the NSE, so day d's row must not use d's US VIX
    h, us, iv, pos = data  # inputs
    r = vol.port_returns(h.index[-1], pos, h)  # returns
    bumped = us.copy()  # a copy to change
    bumped.iloc[-1] = 99  # change only the last day's US VIX
    pd.testing.assert_series_equal(vol.features(r, us, iv)["us_vix"], vol.features(r, bumped, iv)["us_vix"])  # not used
    assert vol.features(r, us, iv)["us_vix"].iloc[-1] == us.iloc[-2]  # the day before is used


def test_lgbm_no_leakage(data):  # questions.md §2.3: the forecast for T is unchanged until T's data is added
    h, us, iv, pos = data  # inputs
    as_of = h.index[650]  # forecast night
    base = vol.lgbm_sigma(as_of, pos, h.loc[:as_of], us, iv)  # only the past exists
    future = h.copy()  # a world where later days are wild
    future.loc[future.index > as_of] *= 50  # change every day after as_of
    assert vol.lgbm_sigma(as_of, pos, future, us, iv) == base  # same forecast
    later = h.index[651]  # once day T is added and becomes the new night ...
    assert vol.lgbm_sigma(later, pos, future, us, iv) != base  # ... the forecast moves


def test_garch_sane(data):  # GARCH on data with ~1% volatility forecasts about 1%
    h, _, _, pos = data  # inputs
    sigma = vol.garch_sigma(h.index[650], pos, h)  # forecast
    assert 0.003 < sigma < 0.03  # the right order of magnitude


def test_fhs_port_scales_with_sigma(data):  # the plug-in: double the volatility, double VaR and ES
    h, _, _, pos = data  # inputs
    a = vol.fhs_port(h.index[650], pos, h, 0.01, "x")  # sigma 1%
    b = vol.fhs_port(h.index[650], pos, h, 0.02, "x")  # sigma 2%
    assert b["var_99"] == pytest.approx(2 * a["var_99"])  # linear in sigma
    assert b["es_975"] == pytest.approx(2 * a["es_975"])  # same for ES


def _tab(ml_z2: float) -> pd.DataFrame:  # a scoring table where everything passes except maybe ML's Z2
    row = {"holm_pof": 0.5, "holm_ind": 0.5, "holm_cc": 0.5, "z2": 0.0, "red_years": 0, "fz0": 1.0}  # passes all
    return pd.DataFrame([row, {**row, "z2": ml_z2, "fz0": 0.9}], index=[vol.BASE, vol.ML])  # ML scores lower


def _fc(gap: float) -> pd.DataFrame:  # ML's VaR is closer to the loss by `gap` every day
    d = pd.bdate_range("2013-01-01", periods=300).date  # days
    loss = np.random.default_rng(1).normal(0, 1, len(d))  # outcomes
    base = pd.DataFrame({"date": d, "loss": loss, "var_975": 3.0, "es_975": 4.0, "method": vol.BASE})  # baseline
    ml = base.assign(var_975=3.0 - gap, es_975=4.0 - gap, method=vol.ML)  # tighter but still above the losses
    return pd.concat([base, ml], ignore_index=True)  # long table


def test_keep_rule():  # keep only with a significantly lower score and no lost gate test
    assert vol.keep_rule(_fc(0.5), _tab(0.0))["keep"]  # clearly better, gate intact -> keep
    k = vol.keep_rule(_fc(0.5), _tab(-5.0))  # better score but ML fails Z2, which GARCH passes
    assert not k["keep"] and k["lost"] == ["Z2"]  # -> no gain from ML
    assert not vol.keep_rule(_fc(0.0), _tab(0.0))["keep"]  # identical scores -> no gain
