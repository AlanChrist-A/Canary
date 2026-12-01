# ADR 0012: USD/INR from ECB reference rates

**Date:** 2026-12-01 · **Status:** Accepted (replaces FBIL/RBI as the main FX source)

**Context:** FRED publishes USD/INR only weekly. On 1 Dec 2026, FBIL's public page showed nothing after 23 Nov, about a week late. Neither can feed a 07:00 IST daily run.

**Decision:** USD/INR = ECB EUR/INR ÷ ECB EUR/USD. These are official rates from the ECB data API: daily, available from 2000, and fixed at 14:15 CET (about 18:45 IST). yfinance `USDINR=X` is the daily cross-check and FBIL the weekly one.

**Trade-off:** a cross rate through EUR is not the exact market USD/INR, and the fix time differs from the NSE and US closes. Both are stated limitations.
