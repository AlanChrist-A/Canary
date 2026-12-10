# Phase 5: all methods on one day (forecast for the trading day after 2024-12-30)

Holdings valued at the close of 2024-12-30: NAV ₹499.55 crore. Numbers are 1-day losses.

| Method | Setting | VaR 99% (₹ cr) | ES 97.5% (₹ cr) | VaR 97.5% (₹ cr) | VaR 99% (% NAV) | t df |
|---|---|---|---|---|---|---|
| M1a | HS 250 | 5.69 | 7.06 | 4.91 | 1.14% |  |
| M1b | HS 500 | 4.94 | 5.86 | 4.01 | 0.99% |  |
| M2 | normal 500d | 5.41 | 5.43 | 4.56 | 1.08% |  |
| M3 | EWMA 0.94 | 5.76 | 5.79 | 4.85 | 1.15% |  |
| M4 | EWMA + t | 6.19 | 6.34 | 4.94 | 1.24% | 8.4 |
| M5 | FHS EWMA 0.94 | 5.37 | 5.95 | 4.96 | 1.07% |  |
| M6 | MC t-copula | 6.19 | 6.33 | 4.94 | 1.24% | 8.4 |

## Component VaR 99% (₹ cr; each column adds up to that method's VaR)

| Holding | M1a | M1b | M2 | M3 | M4 | M5 | M6 |
|---|---|---|---|---|---|---|---|
| NIFTYBEES.NS | 1.83 | 2.05 | 1.92 | 2.19 | 2.36 | 2.36 | 2.41 |
| ONGC.NS | 0.80 | 0.39 | 0.62 | 0.53 | 0.57 | 0.37 | 0.57 |
| RELIANCE.NS | 0.41 | 0.54 | 0.47 | 0.45 | 0.48 | 0.52 | 0.50 |
| INFY.NS | 0.24 | 0.25 | 0.40 | 0.32 | 0.34 | 0.05 | 0.33 |
| NTPC.NS | 0.68 | 0.52 | 0.59 | 0.52 | 0.56 | 0.56 | 0.56 |
| LTGILTBEES.NS | -0.04 | -0.02 | 0.07 | 0.12 | 0.13 | 0.02 | 0.12 |
| SPY | 1.03 | 0.66 | 0.75 | 0.95 | 1.03 | 0.90 | 1.01 |
| XOM | -0.01 | -0.00 | 0.05 | 0.05 | 0.05 | 0.01 | 0.05 |
| GE | 0.26 | 0.17 | 0.15 | 0.14 | 0.15 | 0.15 | 0.15 |
| MSFT | 0.19 | 0.12 | 0.15 | 0.18 | 0.20 | 0.10 | 0.19 |
| C | 0.34 | 0.16 | 0.18 | 0.25 | 0.27 | 0.14 | 0.27 |
| UST10Y | -0.05 | 0.10 | 0.05 | 0.06 | 0.06 | 0.21 | 0.04 |

Settings: [questions.md](questions.md). Conventions: [ADR 0015](../adr/0015-risk-conventions.md).
M6 convergence: [m6_convergence.png](m6_convergence.png).
