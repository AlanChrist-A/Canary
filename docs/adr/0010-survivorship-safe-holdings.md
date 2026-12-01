# ADR 0010: Survivorship-safe holdings with a monthly rebalance

**Date:** 2026-12-01 · **Status:** Accepted

**Decision:** The core holdings are index ETFs. Single stocks (about 4 NSE and 4 US) are chosen by a written rule using only information available in Dec 2006. A delisted stock is sold at its last price and the money moves to the index ETF. Weights are rebalanced monthly, and every position snapshot is stored with its date.

**Why:** Picking today's large caps would hide the companies that failed and make crashes look milder. That is a common rookie mistake.

**Open:** the exact stocks and the dated source are chosen in Phase 3.
