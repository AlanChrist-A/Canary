# ADR 0013: Indian prices from Yahoo, checked against NSE files you download

**Date:** 2026-12-02 · **Status:** Accepted (changes ADR 0005 for India only)

**Context:** In the Phase 0 probe, every NSE and NSE Indices site (nseindia.com, nsearchives.nseindia.com, niftyindices.com, nseindia.in) gave no answer at all to a plain script, for both the old and new bhavcopy formats, the corporate-actions zip and the index snapshot. The sites work in a normal browser. Getting past the block would mean disguising the script as a browser or using a stealth browser, which is bot-detection evasion, so we do not do it.

**Decision:**
- **Indian stocks and ETFs:** Yahoo `.NS` prices (split-adjusted) are the daily source. A sanity rule drops any price more than 25% away from the last good price; in Phase 0 it caught Yahoo showing NIFTYBEES 10x too low on 19-20 Dec 2019.
- **Check:** about once a month you download a few NSE bhavcopy and corporate-actions files in your browser into `data/manual/`. Canary compares them with Yahoo and logs mismatches.
- **Indian bond:** daily proxy LTGILTBEES.NS (Nifty 8-13 yr G-Sec ETF, on Yahoo since May 2018). You download the Nifty 10 yr Benchmark G-Sec index CSV weekly from niftyindices.com, plus once the full 2011-2026 history, and Canary uses the real index wherever it has it.
- **US yields:** daily from Treasury's `current.json` file (its CSV and XML links now return 404); history from FRED.

**Trade-off:** India is no longer "official source first". Yahoo is unofficial and for personal use, so raw data stays private, as before. The daily bond value is an ETF proxy until the weekly index file arrives; those days are marked provisional.
