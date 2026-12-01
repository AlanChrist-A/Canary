# ADR 0002: One INR fund across Indian and US markets

**Date:** 2026-12-01 · **Status:** Accepted

**Decision:** A ₹100 crore paper fund with rupees as its base currency. It holds NSE and US stocks, a Nifty 50 ETF, an S&P 500 ETF, an Indian govt bond index and a US 10-year Treasury. The instruments are stocks, bonds and FX only.

**Why:** FX risk appears naturally and the setup is realistic for an Indian desk. Linear instruments keep the maths learnable.

**Trade-off:** Two calendars and two currencies mean more data-cleaning work. Prices close at different clock times, which is a stated limitation.

**Revisit if:** we add options as an extra.
