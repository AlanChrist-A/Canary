# ADR 0014: The 8 single stocks, final weights and the bond gap

**Date:** 2026-12-10 · **Status:** Accepted (closes the open item in ADR 0010)

**Stocks:** we picked the 4 largest companies by market value in a table dated 2006, so the choice uses only 2006 information.
- **India:** ONGC, Reliance, Infosys, NTPC. Source: Domain-B, "ONGC reclaims most valuable spot from Reliance", 3 Nov 2006 (<https://www.domain-b.com/companies/companies_o/ongc/20061103_reclaims.htm>).
- **US:** ExxonMobil, General Electric, Microsoft, Citigroup. Source: Fortune 500 2006 market values as of 17 Mar 2006 (<https://money.cnn.com/magazines/fortune/fortune500/performers/companies/by_market_value/index.html>).

**Weights:**

| Holding | Weight |
|---|---|
| Nifty 50 ETF (NIFTYBEES) | 30% |
| NSE stocks | 20% (5% each) |
| India G-Sec | 15% |
| S&P 500 ETF (SPY) | 15% |
| US stocks | 10% (2.5% each) |
| US 10-year Treasury | 10% |

The fund is rebalanced back to these weights at the close of the first trading day of each month. It starts at ₹100 crore on the first such day in 2011 when every holding has a price.

**India bond gap:** we hold the G-Sec weight in the first of these that has 500 daily returns by the rebalance day (amended in ADR 0016; LTGILTBEES is therefore bought from 2020-05-01):
1. the Nifty 10 yr G-Sec index from your CSV;
2. LTGILTBEES (from May 2018);
3. cash at 0%.

**Delisting:** a stock with no real trade in the 10 days before a rebalance is sold at its last price. Its money goes to its market's index ETF.

**US 10-year:** every day we hold a new 10-year par bond with semi-annual coupons, priced from DGS10 (`bond.py`). Its daily total return is the price change from the yield move plus coupon interest.

**Known limits:**
- **Index coverage:** the 2006 tables are market-wide, not taken from the index itself.
- **Corporate actions:** GE's 2023-24 spin-offs, Citi's 2011 reverse split and Reliance's 2023 demerger rely on Yahoo's adjusted close.
- **India bond before 2018:** the cash holding understates the bond risk until your G-Sec index CSV arrives.
- **Survivorship:** Yahoo has no data for delisted tickers, so the delisting rule is tested but not triggered by these 8 stocks.
