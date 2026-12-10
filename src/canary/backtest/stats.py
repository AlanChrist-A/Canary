"""Backtest tests, written by hand: Kupiec, Christoffersen, Basel traffic light, Acerbi-Szekely Z2, FZ0, Diebold-Mariano, Holm.

Sign rule: `loss` is a positive number when the fund loses money; VaR and ES are positive losses too.
"""  # what this file does

import numpy as np  # arrays
from scipy import stats  # chi-square, binomial and normal distributions
from scipy.special import xlogy  # x * log(y) with 0 * log(0) = 0 (needed when there are no breaches)

P = 0.01  # VaR 99% -> breach probability 1%
ALPHA = 0.025  # ES 97.5% -> tail probability 2.5%
Z2_CRIT = -0.70  # Acerbi-Szekely 5% critical value at 97.5% (frozen in questions.md)


def kupiec(x: int, t: int, p: float = P) -> tuple[float, float]:  # proportion of failures: (LR, p-value)
    """Is x breaches in t days consistent with a breach chance of p? LR ~ chi-square(1) if yes."""  # null
    phat = x / t  # observed breach rate
    ll_null = xlogy(t - x, 1 - p) + xlogy(x, p)  # log-likelihood if the true rate is p
    ll_alt = xlogy(t - x, 1 - phat) + xlogy(x, phat)  # log-likelihood at the observed rate
    lr = -2 * (ll_null - ll_alt)  # likelihood ratio
    return float(lr), float(stats.chi2.sf(lr, 1))  # statistic, p-value


def _transitions(hits: np.ndarray) -> tuple[int, int, int, int]:  # counts of (yesterday, today) pairs
    a, b = hits[:-1].astype(bool), hits[1:].astype(bool)  # yesterday, today
    return int((~a & ~b).sum()), int((~a & b).sum()), int((a & ~b).sum()), int((a & b).sum())  # n00 n01 n10 n11


def christoffersen(hits: np.ndarray, p: float = P) -> dict:  # independence + conditional coverage
    """Independence: is a breach more likely the day after a breach? Conditional coverage = Kupiec + independence."""
    n00, n01, n10, n11 = _transitions(hits)  # how days follow each other
    pi01 = n01 / (n00 + n01) if n00 + n01 else 0.0  # chance of a breach after a quiet day
    pi11 = n11 / (n10 + n11) if n10 + n11 else 0.0  # chance of a breach after a breach
    pi = (n01 + n11) / (n00 + n01 + n10 + n11)  # chance of a breach after any day
    ll_one = xlogy(n00 + n10, 1 - pi) + xlogy(n01 + n11, pi)  # one shared chance (no clustering)
    ll_two = xlogy(n00, 1 - pi01) + xlogy(n01, pi01) + xlogy(n10, 1 - pi11) + xlogy(n11, pi11)  # two chances
    lr_ind = float(-2 * (ll_one - ll_two))  # independence LR ~ chi-square(1)
    lr_pof, _ = kupiec(int(hits.sum()), len(hits), p)  # coverage part
    lr_cc = lr_pof + lr_ind  # conditional coverage LR ~ chi-square(2)
    return {"lr_ind": lr_ind, "p_ind": float(stats.chi2.sf(lr_ind, 1)),  # independence
            "lr_cc": lr_cc, "p_cc": float(stats.chi2.sf(lr_cc, 2)), "n": (n00, n01, n10, n11)}  # both + counts


def traffic_light(x: int) -> str:  # Basel zone for one year (about 250 days) of 99% VaR
    return "green" if x <= 4 else "yellow" if x <= 9 else "red"  # 0-4 / 5-9 / 10+


def basel_cum_prob(x: int, t: int = 250, p: float = P) -> float:  # chance of x or fewer breaches if VaR is right
    return float(stats.binom.cdf(x, t, p))  # the number the Basel 1996 table prints


def z2(loss: np.ndarray, var: np.ndarray, es: np.ndarray, alpha: float = ALPHA) -> float:  # Acerbi-Szekely ES test
    """Z2 = 1 - sum(loss * [loss > VaR] / ES) / (T alpha). About 0 if ES is right; negative if ES is too small."""
    hit = loss > var  # tail days (VaR at the same 97.5% level as ES)
    return float(1 - np.sum(loss * hit / es) / (len(loss) * alpha))  # the statistic


def fz0(loss: np.ndarray, var: np.ndarray, es: np.ndarray, alpha: float = ALPHA) -> np.ndarray:  # one score per day
    """FZ0 loss of Patton, Ziegel and Chen (2019), written for returns y = -loss, v = -VaR, e = -ES. Lower is better."""
    y, v, e = -loss, -var, -es  # their convention: returns and lower-tail quantiles (negative numbers)
    return -(y <= v).astype(float) * (v - y) / (alpha * e) + v / e + np.log(-e) - 1  # the score


def nw_lag(t: int) -> int:  # Newey-West lag frozen in questions.md
    return int(np.floor(4 * (t / 100) ** (2 / 9)))  # floor(4 (T/100)^(2/9))


def diebold_mariano(d: np.ndarray) -> tuple[float, float]:  # d = score_A - score_B per day: (statistic, p)
    """Equal average scores? Mean of d over its Newey-West (Bartlett) standard error, normal two-sided p-value."""
    t, lag = len(d), nw_lag(len(d))  # length, lag
    u = d - d.mean()  # centred differences
    lrv = u @ u / t  # lag-0 variance
    for j in range(1, lag + 1):  # add autocovariances with Bartlett weights
        lrv += 2 * (1 - j / (lag + 1)) * (u[j:] @ u[:-j]) / t  # weight x covariance at lag j
    dm = float(d.mean() / np.sqrt(lrv / t))  # statistic
    return dm, float(2 * stats.norm.sf(abs(dm)))  # two-sided p-value


def holm(pvals) -> np.ndarray:  # Holm-Bonferroni adjusted p-values (compare each with 5%)
    p = np.asarray(pvals, dtype=float)  # the raw p-values
    order = np.argsort(p)  # smallest first
    adj = np.maximum.accumulate((len(p) - np.arange(len(p))) * p[order])  # p_(i) x (m - i + 1), kept non-decreasing
    out = np.empty_like(p)  # back in the original order
    out[order] = np.minimum(adj, 1.0)  # a p-value never exceeds 1
    return out  # adjusted p-values
