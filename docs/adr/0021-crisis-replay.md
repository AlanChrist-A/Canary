# ADR 0021: Crisis Replay and stress scenarios (Phase 11)

**Status:** accepted, 2026-12-22. Windows and shocks were fixed here before any replay number was computed.

## Crisis windows (first and last close)

| Crisis | From | To | Why these dates |
|---|---|---|---|
| Lehman | 2008-09-12 | 2008-11-20 | Last close before the bankruptcy to the S&P 500's November low |
| Taper tantrum | 2013-05-21 | 2013-08-28 | Day before the Fed's taper hint to the rupee's low |
| Demonetisation | 2016-11-08 | 2016-12-26 | Announcement evening to the Nifty's low |
| Covid crash | 2020-02-19 | 2020-03-23 | S&P 500 peak to low |
| Rate shock | 2022-01-03 | 2022-10-14 | S&P 500 peak to its October low week |

## Choices

| Item | Choice | Why |
|---|---|---|
| Portfolio | Tonight's: INR values at the latest sealed forecast's `as_of` | "What if it happened again tomorrow?" |
| One-day loss | Each past day's returns applied to tonight's values | Same as historical simulation, so it compares directly with 1-day VaR |
| Whole-crisis loss | Holdings bought at the first close and kept: loss at the last close, and the worst point on the way | A crisis lasts weeks; VaR covers one day |
| Compared with | Tonight's sealed VaR 99% and ES 97.5% of M4, the development winner; and M4's breaches inside the window at the time (backtest, 2013 on) | Shows what a 1-day number does not cover |
| India bond | LTGILTBEES starts in May 2018. In 2008, 2013 and 2016 it is assumed not to move, and the report says so | No made-up prices. This probably understates 2013 and overstates 2016 losses |
| 2008 data | Downloaded separately to `data/cache/`, never into bronze: Yahoo prices, the Nifty 50 index in place of NIFTYBEES, FRED `DEXINUS` for USD/INR, FRED `DGS10` | Bronze starts in 2011, and adding rows would change every backtest. The ECB has no rupee rate before 2009 |
| Bad-price rule | Not used for 2008 | It drops moves above 25%, and Citigroup really did move that much |
| Shock formula | India stocks: value x beta to Nifty x move. US assets: price move, then the USD/INR move on top. US 10-year: duration and convexity. India bond: a price move in percent | Needs only position values and sensitivities, so the dashboard publishes no price |
| Betas | Last 500 days, local currency, against NIFTYBEES or SPY | Single stocks do not move one-for-one with the index |

## Hypothetical shocks

| Name | Nifty | S&P 500 | USD/INR | US 10-year | India bond price |
|---|---|---|---|---|---|
| Stocks fall 20% | -20% | -20% | 0 | 0 | 0 |
| Rupee strengthens 10% | 0 | 0 | -10% | 0 | 0 |
| Rupee weakens 10% | 0 | 0 | +10% | 0 | 0 |
| Rates jump | 0 | 0 | 0 | +200 bp | -10% |
| Everything goes wrong | -20% | -20% | -5% | +200 bp | -10% |

The fund holds dollar assets, so a **stronger** rupee is the bad direction for it.
