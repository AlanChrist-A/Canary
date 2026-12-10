"""Risk methods M1-M6 behind one interface: forecast(as_of, positions, history) -> {var_99, es_975, var_975, details}.

positions: INR value of each holding at the close of as_of (pd.Series, symbol -> value).
history:   daily simple returns (rows = dates, columns = symbols). Rows after as_of are ignored.
Loss = -(positions . returns). All numbers are positive INR losses for the next trading day.
Settings are frozen in docs/results/questions.md; conventions are in docs/adr/0015-risk-conventions.md.
"""  # the contract every method follows

import datetime as dt  # dates

import numpy as np  # fast maths on arrays
import pandas as pd  # tables with dates
from scipy import optimize, stats  # fitting and distributions

from canary.config import assert_outside_lock  # refuses locked dates

LAM = 0.94  # EWMA decay (RiskMetrics)
WINDOW = 500  # days used by M2-M6
SEED_DAYS = 30  # EWMA starts from the zero-mean covariance of the window's first 30 days
SEED = 42  # every random step uses this seed
MC_SCENARIOS = 100_000  # M6 scenario count
LEVELS = (0.99, 0.975)  # VaR 99% for breaches; 97.5% for ES and the FZ0 score


def _window(as_of: dt.date, positions: pd.Series, history: pd.DataFrame, n: int) -> tuple:  # last n days + values
    assert_outside_lock(as_of + dt.timedelta(days=1))  # the forecast's target day must not be a locked day
    h = history.loc[:as_of, positions.index]  # only data known at as_of, only what we hold
    if len(h) < n:  # not enough history yet
        raise ValueError(f"need {n} days of returns before {as_of}, have {len(h)}")  # say what is short
    r = h.iloc[-n:].to_numpy(dtype=float)  # the last n days
    if np.isnan(r).any():  # a gap is a data bug, never silently zero
        raise ValueError(f"missing returns in the {n} days before {as_of}")  # say where
    return r, positions.to_numpy(dtype=float)  # returns matrix, values vector


def _out(var99: float, es975: float, var975: float, comp: np.ndarray, index: pd.Index, **details) -> dict:  # result dict
    details["component_var_99"] = pd.Series(comp, index=index)  # each holding's share of VaR 99%
    return {"var_99": float(var99), "es_975": float(es975), "var_975": float(var975), "details": details}  # result


def ewma_cov(r: np.ndarray, lam: float = LAM, seed: int = SEED_DAYS) -> np.ndarray:  # covariance forecast for tomorrow
    s = r[:seed].T @ r[:seed] / seed  # zero-mean seed from the first `seed` days
    for row in r[seed:]:  # each later day, oldest first
        s = lam * s + (1 - lam) * np.outer(row, row)  # recent days count more
    return s  # forecast for the day after the last row


def ewma_vol_path(x: np.ndarray, lam: float = LAM, seed: int = SEED_DAYS) -> tuple:  # per-day vols
    """Volatility forecast for each day after the seed (using only earlier days), and for tomorrow."""  # FHS needs it
    v = np.mean(x[:seed] ** 2, axis=0)  # zero-mean seed variance (per column)
    path = []  # forecasts for days seed..end
    for row in x[seed:]:  # each later day
        path.append(np.sqrt(v))  # today's forecast, made before seeing today
        v = lam * v + (1 - lam) * row**2  # then update with today
    return np.array(path), np.sqrt(v)  # past forecasts, tomorrow's forecast


def normal_var_es(sigma: float) -> tuple[float, float, float]:  # zero-mean normal: (VaR 99, ES 97.5, VaR 97.5)
    z99, z975 = stats.norm.ppf(LEVELS)  # 2.326 and 1.960
    return sigma * z99, sigma * stats.norm.pdf(z975) / (1 - LEVELS[1]), sigma * z975  # ES = sigma phi(z) / 2.5%


def t_var_es(sigma: float, nu: float) -> tuple[float, float, float]:  # unit-variance Student-t scaled by sigma
    c = np.sqrt((nu - 2) / nu)  # makes the t have variance 1
    q99, q975 = stats.t.ppf(LEVELS, nu)  # raw t quantiles
    es = stats.t.pdf(q975, nu) / (1 - LEVELS[1]) * (nu + q975**2) / (nu - 1)  # closed-form t tail mean
    return sigma * c * q99, sigma * c * es, sigma * c * q975  # (VaR 99, ES 97.5, VaR 97.5)


def fit_t_df(z: np.ndarray) -> float:  # degrees of freedom of a unit-variance t, by maximum likelihood
    def nll(nu: float) -> float:  # minus the log-likelihood
        return -stats.t.logpdf(z, nu, scale=np.sqrt((nu - 2) / nu)).sum()  # unit-variance t density

    return float(optimize.minimize_scalar(nll, bounds=(2.05, 100.0), method="bounded").x)  # search 2.05..100


def _parametric(sigma_mat: np.ndarray, v: np.ndarray, index: pd.Index, nu: float | None = None, **details) -> dict:  # M2-M4
    sv = sigma_mat @ v  # covariance times values
    sigma = float(np.sqrt(v @ sv))  # portfolio sigma in INR
    var99, es, var975 = normal_var_es(sigma) if nu is None else t_var_es(sigma, nu)  # bell curve or t
    comp = v * sv / sigma * (var99 / sigma)  # Euler split: adds up to VaR exactly
    return _out(var99, es, var975, comp, index, sigma_inr=sigma, **details)  # result


def _simulated(asset_loss: np.ndarray, index: pd.Index, **details) -> dict:  # M1, M5, M6
    """VaR and ES from scenario losses (rows = scenarios, cols = holdings), plus tail-scenario components."""  # sim
    loss = asset_loss.sum(axis=1)  # portfolio loss per scenario
    var99, var975 = np.quantile(loss, LEVELS)  # NumPy's interpolated quantiles
    es = loss[loss >= var975].mean()  # average of the losses at or beyond VaR 97.5%
    m = max(5, round(0.005 * len(loss)))  # scenarios nearest the VaR 99% cut-off
    near = np.argsort(np.abs(loss - var99))[:m]  # their row numbers
    comp = asset_loss[near].mean(axis=0)  # each holding's average loss there
    comp = comp * var99 / comp.sum()  # rescale so the parts add up to VaR
    return _out(var99, es, var975, comp, index, scenarios=len(loss), **details)  # result


def hs(as_of: dt.date, positions: pd.Series, history: pd.DataFrame, days: int) -> dict:  # M1: replay real past days
    r, v = _window(as_of, positions, history, days)  # last `days` returns
    return _simulated(-r * v, positions.index, method=f"HS {days}")  # today's holdings x past moves


def normal_cov(as_of: dt.date, positions: pd.Series, history: pd.DataFrame) -> dict:  # M2: bell curve, sample cov
    r, v = _window(as_of, positions, history, WINDOW)  # last 500 days
    return _parametric(r.T @ r / WINDOW, v, positions.index, method="normal 500d")  # zero-mean covariance


def ewma_normal(as_of: dt.date, positions: pd.Series, history: pd.DataFrame) -> dict:  # M3: RiskMetrics
    r, v = _window(as_of, positions, history, WINDOW)  # last 500 days
    return _parametric(ewma_cov(r), v, positions.index, method="EWMA 0.94")  # recent days count more


def refit_day(as_of: dt.date, positions: pd.Series, history: pd.DataFrame) -> dt.date:  # monthly refit day
    """First trading day of as_of's month with 500 full days of history (ADR 0016); M4, M6 and Q2 use it."""  # rule
    days = history.loc[:as_of].index  # trading days known at as_of
    month = [d for d in days if (d.year, d.month) == (as_of.year, as_of.month)]  # this month's trading days so far
    return next(d for d in month if len(history.loc[:d, positions.index].dropna()) >= WINDOW)  # first with 500 days


def _refit_df(as_of: dt.date, positions: pd.Series, history: pd.DataFrame) -> tuple:  # (df, refit day)
    """t degrees of freedom, refit on the first trading day of as_of's month (frozen in questions.md)."""  # M4, M6
    refit = refit_day(as_of, positions, history)  # this month's refit day
    r, v = _window(refit, positions, history, WINDOW)  # 500 days ending on the refit day
    port = r @ v  # portfolio P&L with today's holdings
    path, _ = ewma_vol_path(port)  # its EWMA volatility for each day
    return fit_t_df(port[SEED_DAYS:] / path), refit  # fit on EWMA-scaled returns


def ewma_t(as_of: dt.date, positions: pd.Series, history: pd.DataFrame) -> dict:  # M4: EWMA + Student-t
    nu, refit = _refit_df(as_of, positions, history)  # monthly df
    r, v = _window(as_of, positions, history, WINDOW)  # last 500 days
    return _parametric(ewma_cov(r), v, positions.index, nu=nu, method="EWMA + t", df=nu, df_fit_day=refit)  # t quantiles


def fhs(as_of: dt.date, positions: pd.Series, history: pd.DataFrame) -> dict:  # M5: filtered historical simulation
    r, v = _window(as_of, positions, history, WINDOW)  # last 500 days
    path, now = ewma_vol_path(r)  # each asset's past and current EWMA volatility
    with np.errstate(divide="ignore", invalid="ignore"):  # a cash-like asset has zero volatility
        z = np.where(path > 0, r[SEED_DAYS:] / path, 0.0)  # past shocks in "volatility units"
    return _simulated(-(z * now) * v, positions.index, method="FHS EWMA 0.94")  # rescaled to today's volatility


def monte_carlo(as_of: dt.date, positions: pd.Series, history: pd.DataFrame, n: int = MC_SCENARIOS,  # M6
                seed: int = SEED) -> dict:  # correlated Student-t scenarios
    nu, refit = _refit_df(as_of, positions, history)  # same df as M4
    r, v = _window(as_of, positions, history, WINDOW)  # last 500 days
    loss = -simulate(ewma_cov(r), nu, n, seed) * v  # loss per holding per scenario
    return _simulated(loss, positions.index, method="MC t-copula", df=nu, df_fit_day=refit, seed=seed)  # VaR, ES


def simulate(cov: np.ndarray, nu: float, n: int, seed: int = SEED) -> np.ndarray:  # n x k correlated t returns
    live = np.diag(cov) > 0  # assets that move (cash does not)
    chol = np.linalg.cholesky(cov[np.ix_(live, live)])  # L with L L' = covariance
    rng = np.random.default_rng(seed)  # fixed seed
    z = rng.standard_normal((n, live.sum())) @ chol.T  # correlated bell-curve moves
    w = rng.chisquare(nu, size=(n, 1)) / nu  # one shared "how wild is today" draw per scenario
    out = np.zeros((n, len(cov)))  # zero moves for cash
    out[:, live] = z / np.sqrt(w) * np.sqrt((nu - 2) / nu)  # t moves with the EWMA covariance
    return out  # simulated returns


METHODS = {  # the 7 frozen variants; the backtest only ever calls METHODS[name](as_of, positions, history)
    "M1a": lambda a, p, h: hs(a, p, h, 250),  # HS 250 days
    "M1b": lambda a, p, h: hs(a, p, h, 500),  # HS 500 days
    "M2": normal_cov,  # normal variance-covariance
    "M3": ewma_normal,  # EWMA normal
    "M4": ewma_t,  # EWMA + Student-t
    "M5": fhs,  # filtered historical simulation
    "M6": monte_carlo,  # Monte Carlo t-copula
}
