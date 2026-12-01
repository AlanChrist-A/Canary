# ADR 0011: History starts in January 2011

**Date:** 2026-12-01 · **Status:** Accepted (replaces the 2007 start)

**Context:** In the Phase 0 check, the NSE Indices site returned no Nifty 10 yr Benchmark G-Sec values before 3 Jan 2011, the index base date with a value of 1000. The index is our Indian bond.

**Decision:** All data starts on 3 Jan 2011. The years 2011-2012 warm up the 500-day windows. Walk-forward tests run over 2013-2024. The locked window (Jan 2025 to Nov 2026) is unchanged.

**Trade-off:** the 2008 crisis drops out of the backtest. Crisis Replay still replays 2008 on the assets that have 2008 data, and says that the Indian bond is missing.
