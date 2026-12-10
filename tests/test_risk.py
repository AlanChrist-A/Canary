"""Phase 5 tests: textbook values, property tests (ES >= VaR, scale, components add up) and the lock guard."""  # what

import datetime as dt  # dates

import numpy as np  # arrays
import pandas as pd  # tables
import pytest  # test runner
from scipy import stats  # reference distributions

from canary.risk import methods as m  # code under test

AS_OF = dt.date(2020, 6, 30)  # a development-window day


def _history(n: int = 600, k: int = 4, seed: int = 1) -> pd.DataFrame:  # fake fat-tailed daily returns
    rng = np.random.default_rng(seed)  # fixed seed so the test never flips
    days = pd.bdate_range(end=AS_OF, periods=n).date  # business days ending on AS_OF
    r = 0.01 * rng.standard_t(5, size=(n, k)) + 0.004 * rng.standard_t(5, size=(n, 1))  # own move + shared move
    return pd.DataFrame(r, index=pd.Index(days, name="date"), columns=[f"A{i}" for i in range(k)])  # one col each


POS = pd.Series([4e8, 3e8, 2e8, 1e8], index=["A0", "A1", "A2", "A3"])  # INR value of each holding
HIST = _history()  # shared fake history


@pytest.mark.parametrize("name", list(m.METHODS))  # every method variant
def test_es_at_least_var(name):  # the average of the worst days is never below the cut-off
    f = m.METHODS[name](AS_OF, POS, HIST)  # one forecast
    assert f["es_975"] >= f["var_975"] > 0  # ES 97.5% >= VaR 97.5%, both losses
    assert f["var_99"] > f["var_975"]  # the 1% cut-off is further out than the 2.5% one


@pytest.mark.parametrize("name", list(m.METHODS))  # every method variant
def test_double_positions_double_var(name):  # risk scales with size (positive homogeneity)
    one, two = m.METHODS[name](AS_OF, POS, HIST), m.METHODS[name](AS_OF, 2 * POS, HIST)  # same day, 2x holdings
    for key in ("var_99", "es_975", "var_975"):  # every number
        assert two[key] == pytest.approx(2 * one[key], rel=1e-9)  # exactly double


@pytest.mark.parametrize("name", list(m.METHODS))  # every method variant
def test_components_add_up(name):  # each holding's share sums to the total VaR 99%
    f = m.METHODS[name](AS_OF, POS, HIST)  # one forecast
    assert f["details"]["component_var_99"].sum() == pytest.approx(f["var_99"], rel=1e-9)  # Euler / rescaled


def test_normal_matches_formula():  # M2 = 2.326 x portfolio sigma (zero mean)
    r = HIST.iloc[-500:].to_numpy()  # last 500 days
    sigma = np.sqrt(POS.to_numpy() @ (r.T @ r / 500) @ POS.to_numpy())  # zero-mean portfolio sigma
    f = m.METHODS["M2"](AS_OF, POS, HIST)  # the method
    assert f["var_99"] == pytest.approx(stats.norm.ppf(0.99) * sigma)  # z x sigma
    assert f["es_975"] == pytest.approx(sigma * stats.norm.pdf(stats.norm.ppf(0.975)) / 0.025)  # normal ES


def test_normal_es_textbook():  # Hull: normal ES 97.5% = 2.338 sigma, VaR 99% = 2.326 sigma
    assert m.normal_var_es(1.0) == pytest.approx((2.3263, 2.3378, 1.9600), abs=1e-4)  # (VaR99, ES975, VaR975)


def test_t_es_matches_simulation():  # the closed-form t ES agrees with a big simulation
    nu = 5.0  # degrees of freedom
    var99, es975, _ = m.t_var_es(1.0, nu)  # closed form, unit variance
    z = stats.t.rvs(nu, size=2_000_000, random_state=0) * np.sqrt((nu - 2) / nu)  # unit-variance t draws
    assert var99 == pytest.approx(np.quantile(z, 0.99), rel=0.01)  # quantile
    assert es975 == pytest.approx(z[z >= np.quantile(z, 0.975)].mean(), rel=0.01)  # tail mean


def test_hs_is_interpolated_quantile():  # M1a reads NumPy's quantile of the last 250 losses
    loss = -(HIST.iloc[-250:].to_numpy() @ POS.to_numpy())  # replayed losses
    f = m.METHODS["M1a"](AS_OF, POS, HIST)  # the method
    assert f["var_99"] == pytest.approx(np.quantile(loss, 0.99))  # same number
    assert f["details"]["scenarios"] == 250  # it used 250 days


def test_ewma_seed_and_recursion():  # S = 0.94 S + 0.06 r r' after a 30-day zero-mean seed
    r = HIST.iloc[-500:].to_numpy()  # the window
    s = r[:30].T @ r[:30] / 30  # seed
    for row in r[30:]:  # recursion, one day at a time
        s = 0.94 * s + 0.06 * np.outer(row, row)  # RiskMetrics update
    assert np.allclose(m.ewma_cov(r), s)  # same matrix


def test_t_fit_recovers_df():  # maximum likelihood finds roughly the true degrees of freedom
    z = stats.t.rvs(4, size=20_000, random_state=3) * np.sqrt(2 / 4)  # unit-variance t with 4 df
    assert m.fit_t_df(z) == pytest.approx(4, rel=0.15)  # close to 4


def test_m6_seeded():  # same seed -> same answer; the default is seed 42
    a, b = m.METHODS["M6"](AS_OF, POS, HIST), m.METHODS["M6"](AS_OF, POS, HIST)  # two runs
    assert a["var_99"] == b["var_99"]  # identical
    assert a["details"]["seed"] == 42 and a["details"]["scenarios"] == 100_000  # frozen settings


def test_m6_close_to_m4():  # with the same sigma and df, simulation agrees with the closed form
    m4, m6 = m.METHODS["M4"](AS_OF, POS, HIST), m.METHODS["M6"](AS_OF, POS, HIST)  # both t methods
    assert m6["var_99"] == pytest.approx(m4["var_99"], rel=0.03)  # within 3%


def test_lock_guard_blocks_locked_target():  # forecasting from 2024-12-31 targets 2025: refused
    with pytest.raises(ValueError, match="locked"):  # the guard fires
        m.METHODS["M1a"](dt.date(2024, 12, 31), POS, HIST)  # target day is locked


@pytest.mark.parametrize("name", list(m.METHODS))  # every method variant
def test_no_look_ahead(name):  # rows after as_of never change the forecast
    day = HIST.index[-10]  # an earlier as_of
    assert m.METHODS[name](day, POS, HIST)["var_99"] == m.METHODS[name](day, POS, HIST.loc[:day])["var_99"]  # same
