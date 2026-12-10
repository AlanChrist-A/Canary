# Phase 5: all methods on one day (forecast for the trading day after 2024-12-30)

Holdings valued at the close of 2024-12-30: NAV ₹481.76 crore. Numbers are 1-day losses.

| Method | Setting | VaR 99% (₹ cr) | ES 97.5% (₹ cr) | VaR 97.5% (₹ cr) | VaR 99% (% NAV) | t df |
|---|---|---|---|---|---|---|
| M1a | HS 250 | 5.48 | 6.80 | 4.74 | 1.14% |  |
| M1b | HS 500 | 4.76 | 5.65 | 3.87 | 0.99% |  |
| M2 | normal 500d | 5.21 | 5.24 | 4.39 | 1.08% |  |
| M3 | EWMA 0.94 | 5.56 | 5.58 | 4.68 | 1.15% |  |
| M4 | EWMA + t | 5.97 | 6.12 | 4.77 | 1.24% | 8.4 |
| M5 | FHS EWMA 0.94 | 5.18 | 5.74 | 4.78 | 1.07% |  |
| M6 | MC t-copula | 5.97 | 6.11 | 4.77 | 1.24% | 8.4 |

## Component VaR 99% (₹ cr; each column adds up to that method's VaR)

| Holding | M1a | M1b | M2 | M3 | M4 | M5 | M6 |
|---|---|---|---|---|---|---|---|
| NIFTYBEES.NS | 1.77 | 1.98 | 1.85 | 2.11 | 2.27 | 2.27 | 2.33 |
| ONGC.NS | 0.77 | 0.37 | 0.60 | 0.51 | 0.55 | 0.36 | 0.55 |
| RELIANCE.NS | 0.39 | 0.52 | 0.45 | 0.43 | 0.46 | 0.50 | 0.48 |
| INFY.NS | 0.23 | 0.24 | 0.39 | 0.31 | 0.33 | 0.05 | 0.32 |
| NTPC.NS | 0.66 | 0.50 | 0.56 | 0.50 | 0.54 | 0.54 | 0.54 |
| LTGILTBEES.NS | -0.04 | -0.02 | 0.07 | 0.11 | 0.12 | 0.02 | 0.12 |
| SPY | 1.00 | 0.64 | 0.73 | 0.92 | 0.99 | 0.87 | 0.97 |
| XOM | -0.01 | -0.00 | 0.05 | 0.05 | 0.05 | 0.01 | 0.05 |
| GE | 0.25 | 0.16 | 0.15 | 0.13 | 0.14 | 0.14 | 0.14 |
| MSFT | 0.18 | 0.11 | 0.14 | 0.18 | 0.19 | 0.09 | 0.19 |
| C | 0.33 | 0.15 | 0.18 | 0.24 | 0.26 | 0.13 | 0.26 |
| UST10Y | -0.05 | 0.09 | 0.05 | 0.05 | 0.06 | 0.20 | 0.04 |

Settings: [questions.md](questions.md). Conventions: [ADR 0015](../adr/0015-risk-conventions.md).
M6 convergence: [m6_convergence.png](m6_convergence.png).
