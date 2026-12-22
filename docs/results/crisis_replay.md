# Phase 11: Crisis Replay and stress scenarios

Portfolio: holdings at the close of 2026-12-10, worth ₹575.19 crore. Rules: [ADR 0021](../adr/0021-crisis-replay.md).
Tonight's sealed M4 forecast: VaR 99% ₹5.44 crore, ES 97.5% ₹5.61 crore, for **one day**.

## Past crises on tonight's portfolio

| Crisis | Days | Worst day (₹ cr) | x VaR | x ES | Days over VaR | Loss at the end (₹ cr) | Worst point (₹ cr, % fund) | M4 breaches at the time |
|---|---|---|---|---|---|---|---|---|
| Lehman 2008 | 49 | 40.02 on 2008-10-24 | 7.4 | 7.1 | 25 | 146.90 | 146.90 (25.5%) on 2008-11-20 | - |
| Taper tantrum 2013 | 71 | 10.35 on 2013-08-16 | 1.9 | 1.8 | 6 | -15.39 | 15.06 (2.6%) on 2013-06-24 | 2 |
| Demonetisation 2016 | 34 | 5.47 on 2016-11-11 | 1.0 | 1.0 | 1 | -0.92 | 7.76 (1.3%) on 2016-11-21 | 0 |
| Covid crash 2020 | 23 | 37.82 on 2020-03-12 | 6.9 | 6.7 | 13 | 142.49 | 142.49 (24.8%) on 2020-03-23 | 3 |
| Rate shock 2022 | 203 | 15.03 on 2022-06-13 | 2.8 | 2.7 | 17 | 20.81 | 55.12 (9.6%) on 2022-06-20 | 2 |

A negative loss is a gain. "Days over VaR" uses tonight's VaR; "M4 breaches at the time" uses the VaR that M4 forecast then, which had already risen as markets became wilder.

![P&L paths](crisis_replay.png)

## What this shows

- The worst single day (Lehman 2008) loses 7.4 times tonight's VaR and 7.1 times tonight's ES. VaR says how often a loss is exceeded, not how bad it gets.
- The deepest crisis (Lehman 2008) loses 25.5% of the fund over weeks. A 1-day VaR does not cover that.

## Hypothetical shocks (instant, ₹ crore)

| Shock | India stocks | US stocks | US 10-year | India bond | Total | % fund |
|---|---|---|---|---|---|---|
| Stocks fall 20% | -52.60 | -26.59 | +0.00 | +0.00 | -79.19 | -13.8% |
| Rupee strengthens 10% | +0.00 | -14.20 | -5.85 | +0.00 | -20.05 | -3.5% |
| Rupee weakens 10% | +0.00 | +14.20 | +5.85 | +0.00 | +20.05 | +3.5% |
| Rates jump | +0.00 | +0.00 | -8.28 | -8.68 | -16.97 | -2.9% |
| Everything goes wrong | -52.60 | -32.36 | -10.79 | -8.68 | -104.44 | -18.2% |

## Limits

- No India bond price exists for Lehman 2008, Taper tantrum 2013, Demonetisation 2016, so that part of the fund is assumed not to move there.
- 2008 uses the Nifty 50 price index instead of the ETF, so it leaves out dividends.
- Five past crises are examples, not a forecast. The next one will be different.
