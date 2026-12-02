"""Phase 0 kill-shot: does a plain 99% historical VaR work on a 2-asset proxy fund?

Fund: INR 100 crore, 50% Nifty 50 ETF (NIFTYBEES, in INR) + 50% S&P 500 ETF (SPY, converted to INR).
Data: Yahoo prices (a stand-in until the official feeds are wired in Phase 1) and ECB USD/INR.
Test: forecast each day's 99% VaR from the previous 250 days, 2013-2024, and count breaches.
This is a feasibility check, not a research result: no method choice is made from it.
"""  # what this file does

import datetime as dt  # dates

import matplotlib  # charting library

matplotlib.use("Agg")  # draw to files, not to a window
import matplotlib.pyplot as plt  # charts (imported after choosing the Agg backend)
import pandas as pd  # tables and time series
from scipy.special import xlogy  # x*log(y) that treats 0*log(0) as 0
from scipy.stats import chi2  # chi-squared distribution for the Kupiec p-value

from canary.config import RESULTS_DIR, assert_before_lock  # output folder + locked-window guard

FUND_INR = 100 * 10**7  # INR 100 crore = 1,000,000,000 rupees
WEIGHTS = pd.Series({"nifty": 0.5, "sp500": 0.5})  # target weights, reset every day (simplest for a proxy)
WINDOW = 250  # days of history behind each VaR forecast (about one trading year)
ALPHA = 0.99  # VaR confidence level: a breach should happen on about 1% of days
DATA_START, TEST_START, TEST_END = "2011-01-01", "2013-01-01", "2024-12-31"  # 2011-12 is warm-up only


PRICE_CAP = 0.25  # an index ETF never really moves 25% in a day; such a jump is a bad price


def drop_bad_prices(prices: pd.Series, cap: float = PRICE_CAP) -> tuple[pd.Series, int]:  # (clean prices, how many dropped)
    keep, last = [], None  # which rows to keep; the last price we trusted
    for p in prices:  # walk forward in time (uses only the past, so no look-ahead)
        ok = last is None or abs(p / last - 1) <= cap  # close enough to the last good price?
        keep.append(ok)  # remember the verdict
        last = p if ok else last  # only a good price becomes the new reference
    dropped = len(keep) - sum(keep)  # number of bad prices
    return prices[keep], dropped  # missing days are later carried forward by the union calendar


def portfolio_losses(nifty_inr: pd.Series, spy_usd: pd.Series, usdinr: pd.Series) -> pd.Series:  # daily loss in INR
    df = pd.concat({"nifty": nifty_inr, "spy": spy_usd, "fx": usdinr}, axis=1).sort_index()  # all dates from all three
    traded = df["nifty"].notna() | df["spy"].notna()  # union calendar: a day either market traded
    df = df.ffill()[traded].dropna()  # carry the last price over holidays, keep traded days, drop the start-up gap
    prices = pd.DataFrame({"nifty": df["nifty"], "sp500": df["spy"] * df["fx"]})  # both assets now in rupees
    returns = prices.pct_change().dropna()  # daily % change; 0 on a market's holiday because the price was carried
    pnl = FUND_INR * (returns * WEIGHTS).sum(axis=1)  # hypothetical P&L: yesterday's holdings at today's prices
    return -pnl  # losses are positive numbers (the risk convention)


def hs_var(losses: pd.Series, window: int = WINDOW, alpha: float = ALPHA) -> pd.Series:  # historical-simulation VaR
    return losses.rolling(window).quantile(alpha).shift(1)  # 99th percentile of the PAST window; shift = no peeking


def kupiec(breaches: int, days: int, p: float = 1 - ALPHA) -> tuple[float, float]:  # (test statistic, p-value)
    rate = breaches / days  # breach rate we actually saw
    ll_model = xlogy(days - breaches, 1 - p) + xlogy(breaches, p)  # log-likelihood if the true rate is p
    ll_seen = xlogy(days - breaches, 1 - rate) + xlogy(breaches, rate)  # log-likelihood at the observed rate
    lr = -2 * (ll_model - ll_seen)  # likelihood ratio: big means "the rate is not p"
    return float(lr), float(chi2.sf(lr, df=1))  # p-value < 0.05 means reject the model


def traffic_light(breaches_in_250: int) -> str:  # Basel zone for 250 days at 99%
    if breaches_in_250 <= 4:  # 0-4 breaches
        return "green"  # model accepted
    return "yellow" if breaches_in_250 <= 9 else "red"  # 5-9 yellow (penalty), 10+ red (model rejected)


def run() -> dict:  # download, test, chart, and write the results summary
    from canary.sources import usdinr_ecb, yahoo_close  # imported here so `canary version` stays fast

    assert_before_lock(dt.date.fromisoformat(TEST_END))  # the test must end before the locked window
    nifty = yahoo_close("NIFTYBEES.NS", DATA_START, "2025-01-01")  # Yahoo's end date is exclusive
    spy = yahoo_close("SPY", DATA_START, "2025-01-01")  # same range for the US ETF
    fx = usdinr_ecb(DATA_START, TEST_END)  # rupees per dollar from ECB
    nifty, bad_nifty = drop_bad_prices(nifty)  # Yahoo had NIFTYBEES 10x too low on 19-20 Dec 2019
    spy, bad_spy = drop_bad_prices(spy)  # same rule for the US ETF
    losses = portfolio_losses(nifty, spy, fx)  # daily fund losses in INR
    assert_before_lock(losses.index.max().date())  # double-check no locked day slipped in
    var = hs_var(losses)  # VaR forecast for every day
    loss_t, var_t = losses[TEST_START:TEST_END], var[TEST_START:TEST_END]  # keep only the test years
    breach = loss_t > var_t  # True on days the loss beat the forecast
    lr, pval = kupiec(int(breach.sum()), len(breach))  # is the overall breach rate about 1%?
    zones = breach.rolling(250).sum().dropna().map(lambda b: traffic_light(int(b)))  # zone of every 250-day window
    summary = {  # the numbers we report
        "days": len(breach), "breaches": int(breach.sum()), "expected": round(len(breach) * (1 - ALPHA), 1),
        "kupiec_lr": round(lr, 2), "kupiec_p": round(pval, 3),
        "zone_share": zones.value_counts(normalize=True).round(3).to_dict(),  # share of windows per zone
        "worst_breach_crore": round(float((loss_t - var_t)[breach].max() / 1e7), 2),  # biggest excess, INR crore
        "bad_prices_dropped": {"NIFTYBEES": bad_nifty, "SPY": bad_spy},  # data errors removed before testing
    }
    _chart(loss_t, var_t, breach)  # save the picture
    _write_md(summary)  # save the summary table
    return summary  # also returned for printing


def _chart(loss: pd.Series, var: pd.Series, breach: pd.Series) -> None:  # losses vs the VaR line
    fig, ax = plt.subplots(figsize=(12, 4.5))  # wide chart for 12 years
    ax.plot(loss.index, loss / 1e7, lw=0.5, color="#888", label="Daily loss (INR crore)")  # losses in grey
    ax.plot(var.index, var / 1e7, lw=1.2, color="#1f6feb", label="99% HS VaR, 250 days")  # forecast in blue
    ax.scatter(loss.index[breach], (loss / 1e7)[breach], s=10, color="#d1242f", label="Breach")  # breaches in red
    ax.set_title("Canary kill-shot: 50/50 Nifty ETF + S&P 500 ETF in INR, 2013-2024")  # chart title
    ax.set_ylabel("INR crore (gain below 0)")  # y-axis label
    ax.legend(loc="upper left")  # legend box
    fig.tight_layout()  # trim spare margins
    fig.savefig(RESULTS_DIR / "killshot.png", dpi=130)  # write the PNG
    plt.close(fig)  # free memory


def _write_md(s: dict) -> None:  # write the summary as markdown
    text = (  # the file content
        "# Kill-shot result (Phase 0)\n\n"
        "Proxy fund: INR 100 crore, 50% NIFTYBEES + 50% SPY in INR, reset daily. 99% historical VaR, 250-day window.\n"
        "Data: Yahoo prices (stand-in) and ECB USD/INR. Test years 2013-2024 (2011-12 warm-up). Feasibility only.\n\n"
        "| Measure | Value |\n|---|---|\n"
        f"| Test days | {s['days']} |\n| Breaches | {s['breaches']} (expected about {s['expected']}) |\n"
        f"| Kupiec LR (p-value) | {s['kupiec_lr']} ({s['kupiec_p']}) |\n"
        f"| Share of 250-day windows by zone | {s['zone_share']} |\n"
        f"| Worst loss above VaR | INR {s['worst_breach_crore']} crore |\n"
        f"| Bad Yahoo prices dropped (>25% jump) | {s['bad_prices_dropped']} |\n\n"
        "![Losses vs VaR](killshot.png)\n"
    )
    (RESULTS_DIR / "killshot.md").write_text(text, encoding="utf-8")  # save it next to the chart
