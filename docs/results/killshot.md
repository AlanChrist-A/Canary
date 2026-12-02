# Kill-shot result (Phase 0)

Proxy fund: INR 100 crore, 50% NIFTYBEES + 50% SPY in INR, reset daily. 99% historical VaR, 250-day window.
Data: Yahoo prices (stand-in) and ECB USD/INR. Test years 2013-2024 (2011-12 warm-up). Feasibility only.

| Measure | Value |
|---|---|
| Test days | 3110 |
| Breaches | 56 (expected about 31.1) |
| Kupiec LR (p-value) | 16.27 (0.0) |
| Share of 250-day windows by zone | {'green': 0.567, 'yellow': 0.319, 'red': 0.114} |
| Worst loss above VaR | INR 5.61 crore |
| Bad Yahoo prices dropped (>25% jump) | {'NIFTYBEES': 2, 'SPY': 0} |

![Losses vs VaR](killshot.png)
