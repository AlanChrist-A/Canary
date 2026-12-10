"""US 10-year Treasury priced from its yield: price, duration, convexity, and a daily total-return index.

Convention: coupons paid `freq` times a year, yields in percent (4.25 = 4.25%), price per 100 of face value.
A fractional number of periods is allowed (same maths as Excel's PV function).
"""  # what this file does

import pandas as pd  # tables

YEARS = 10.0  # the bond is always a fresh 10-year (constant maturity, like the DGS10 yield)
FREQ = 2  # US Treasuries pay coupons twice a year


def price(yld: float, coupon: float, years: float, freq: int = FREQ) -> float:  # price per 100 face
    r = yld / 100 / freq  # yield per coupon period
    n = years * freq  # number of coupon periods left
    c = coupon / freq  # coupon paid each period (per 100 face)
    disc = (1 + r) ** -n  # what 1 paid at maturity is worth today
    annuity = n if r == 0 else (1 - disc) / r  # value today of 1 paid every period (zero yield: just n)
    return c * annuity + 100 * disc  # coupons + face value, both discounted


def macaulay_duration(yld: float, coupon: float, years: float, freq: int = FREQ) -> float:  # in years
    r, n, c = yld / 100 / freq, round(years * freq), coupon / freq  # per-period yield, periods, coupon
    flows = [(k, c + (100 if k == n else 0)) for k in range(1, n + 1)]  # (period, cash) for each payment
    pv = [cf * (1 + r) ** -k for k, cf in flows]  # each payment's value today
    return sum(k * v for (k, _), v in zip(flows, pv, strict=True)) / sum(pv) / freq  # value-weighted time, in years


def modified_duration(yld: float, coupon: float, years: float, freq: int = FREQ) -> float:  # % price fall per 1% yield
    return macaulay_duration(yld, coupon, years, freq) / (1 + yld / 100 / freq)  # Macaulay / (1 + periodic yield)


def convexity(yld: float, coupon: float, years: float, freq: int = FREQ) -> float:  # curve of price vs yield
    r, n, c = yld / 100 / freq, round(years * freq), coupon / freq  # per-period yield, periods, coupon
    flows = [(k, c + (100 if k == n else 0)) for k in range(1, n + 1)]  # (period, cash) for each payment
    p = sum(cf * (1 + r) ** -k for k, cf in flows)  # bond price
    second = sum(cf * k * (k + 1) * (1 + r) ** -(k + 2) for k, cf in flows)  # second derivative wrt periodic yield
    return second / p / freq**2  # in years squared


def daily_return(y_prev: float, y_now: float, days: int) -> float:  # one day's total return of the 10-year
    """Yesterday we bought a new 10-year at par (coupon = yesterday's yield). Today it is `days` older:
    revalue it at today's yield and add the coupon interest earned. Then roll into a new par bond."""  # idea
    t = days / 365.0  # time that passed, in years
    move = price(y_now, y_prev, YEARS - t) / 100 - 1  # price change from the yield move (and one day of ageing)
    carry = y_prev / 100 * t  # coupon interest earned over those days
    return move + carry  # total return as a fraction


def total_return_index(yields: pd.Series, start: float = 100.0) -> pd.Series:  # yield by date -> price index
    dates = pd.to_datetime(pd.Series(yields.index))  # to count calendar days between rows
    gaps = dates.diff().dt.days.to_numpy()  # days since the previous row
    level, out = start, [start]  # first day = start value
    for i in range(1, len(yields)):  # every later day
        level *= 1 + daily_return(yields.iloc[i - 1], yields.iloc[i], int(gaps[i]))  # grow by that day's return
        out.append(level)  # remember it
    return pd.Series(out, index=yields.index, name="UST10Y")  # same dates as the input
