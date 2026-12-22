# ADR 0005: Official sources as the main source, yfinance as the check source

**Date:** 2026-12-01 · **Status:** Accepted

**Decision:** The main sources are NSE bhavcopy, NSE Indices, Tiingo, Treasury.gov / FRED and the ECB reference rates (see ADR 0012). yfinance is a second copy of prices, compared each day. Mismatches beyond the tolerance are stored and raise an alert, and they are never silently fixed.

**Why:** Official sources have clearer terms. A cross-source check is a real bank data-quality control.

**Licence rule:** Raw prices stay in the private R2 bucket. Only computed results are public.

**Review 2026-12-22 (Phase 13):** partly replaced by ADR 0013: Yahoo is the main source for India, and stands in for Tiingo until its key arrives. Raw prices stay on the laptop. The licence rule still holds and `tests/test_app.py` checks it.
