# ADR 0005: Official sources as the main source, yfinance as the check source

**Date:** 2026-12-01 · **Status:** Accepted

**Decision:** The main sources are NSE bhavcopy, NSE Indices, Tiingo, Treasury.gov / FRED and FBIL / RBI. yfinance is a second copy of prices, compared each day. Mismatches beyond the tolerance are stored and raise an alert, and they are never silently fixed.

**Why:** Official sources have clearer terms. A cross-source check is a real bank data-quality control.

**Licence rule:** Raw prices stay in the private R2 bucket. Only computed results are public.
