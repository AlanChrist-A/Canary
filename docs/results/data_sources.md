# Pre-build checks (done 2026-12-01, before Phase 0)

These are the items that were left unconfirmed when the plan was approved. Each one was checked against the live source today. "Verified" means seen directly, not taken from a third-party page.

## 1. Data sources

| Source | What we checked | Result | Effect on the plan |
|---|---|---|---|
| **NSE Indices**: Nifty 10 yr Benchmark G-Sec | Browser query of the historical-data form for 2007, 2010, 2011 and Oct–Nov 2026 | ✅ Data up to the same day (30 Nov 2026 was available on 1 Dec). ❌ **No values before 3 Jan 2011** (the base date, value 1000). One weekend row appeared (Sun 08 Nov 2026, a special session). The site uses Akamai bot protection. The form works in a browser; scripted download is not confirmed | History now starts in 2011 (ADR 0011). In Phase 0, decide how to fetch it daily: a polite scripted download (needs your OK), or an NSE-listed G-Sec ETF as proxy plus a weekly manual refresh |
| **NSE bhavcopy** (stocks, ETFs) | NSE archive pages, NSE circulars and community reports | ✅ Exists. The format changed on 8 Jul 2024: the old `cmDDMMMYYYYbhav.csv.zip` was replaced by UDiFF `BhavCopy_NSE_CM_0_0_0_YYYYMMDD_F_0000.csv.zip`. The site needs a browser-like session (cookies). The public pages now also appear under `nseindia.in` | The silver layer must join the two formats with no gap (Phase 2 test). Scripted fetch is tested in Phase 0 |
| **NSE corporate actions** | NSE report descriptions | ✅ A daily `BcDDMMYY.csv` file, plus a corporate-actions page with date ranges and CSV export | Used for split and bonus adjustments in Phase 2 |
| **Tiingo** (US stocks, S&P 500 ETF) | Tiingo pricing page | ✅ Free: 30+ years of history, 500 unique symbols per month, 50 requests per hour, 1,000 per day, 1 GB per month, internal use only | About 10 symbols is far below the limits. Raw data stays private |
| **US Treasury yields** | Treasury.gov daily par yield page; FRED `DGS10` CSV | ✅ On 1 Dec, Treasury had 30 Nov; FRED stopped at 27 Nov. FRED history goes back to 1962. Holidays are skipped (11 Nov) | Treasury.gov is the daily source and FRED is the history and check source |
| **FBIL USD/INR** | fbil.org.in reference-rate page | ⚠️ The latest public value on 1 Dec was **23 Nov**, about a week behind. CSV export exists. No commercial use without permission | Too late for a daily run, so it becomes a weekly check only |
| **ECB reference rates** (new) | ECB data API, series `EXR/D.INR.EUR.SP00.A` and `EXR/D.USD.EUR.SP00.A` | ✅ Same-day values (1 Dec available on 1 Dec). INR history from 13 Jan 2000 | Main USD/INR source = EUR/INR ÷ EUR/USD (ADR 0012) |
| **Stooq** | Third-party reports | ❌ Needs a captcha-issued API key since about Mar 2026 | Not used |

## 2. Tools and services

| Item | Result (Verified 2026-12-01) | Effect |
|---|---|---|
| R2 Data Catalog | Renamed **Basin Catalog**. **Generally available since 1 Oct 2026** (no longer beta). Free each month: 1M catalog operations and 10 GB of compaction. Storage is $0.015/GB-month after 10 GB free. **Needs an R2 subscription and a linked payment card** | Expected cost is $0 at our size [Estimate]. You must have a card on the Cloudflare account |
| Apache Airflow | Latest is **3.4.0**, needs Python ≥ 3.11. Image `apache/airflow:3.4.0-python3.12` is 665 MB compressed (slim: 261 MB) | The plan now uses Airflow 3.4 |
| PySpark + Iceberg | Latest PySpark is 4.3.0, but `iceberg-spark-runtime` (latest 1.11.0) exists only for **Spark 4.0 and 4.1** | Pin **PySpark 4.1.4** (`apache/spark:4.1.4-python3`, 808 MB) with `iceberg-spark-runtime-4.1_2.13:1.11.0` |
| PyIceberg | Latest is 0.12.0 | Fine on Python 3.12 |
| Great Expectations | Latest is 1.25.0, needs Python 3.10-3.14 | Fine on Python 3.12 |

## 3. RAM (Docker Desktop, one container at a time)

| Workload | Peak RAM | Notes |
|---|---|---|
| Airflow 3.4 standalone (idle, UI + scheduler up) | **1.17 GB** | Ready in about 1 minute. Running DAGs will add to this |
| Spark 4.1 local, 20M rows with a shuffle, driver 1 GB | **1.45 GB** | Sanity result 2.32, close to the normal 99% quantile of 2.33 |
| Docker Desktop on the laptop | Free RAM **6.94 GB** without Docker, **2.56 GB** with Docker idle after the tests | The Docker VM kept about **4.4 GB** (it holds cached memory; its cap is 7.65 GB) |

**Conclusion:** each container fits, but the Docker VM itself is the problem. Proposal for Phase 0: cap the VM at about 3 GB using `.wslconfig` (it needs your OK, since it is a system setting), run Airflow and Spark one at a time, and stop Docker after each run.

## 4. Phase 0 results (2026-12-02)

| Check | Result | Effect |
|---|---|---|
| Plain-script probe ([source_probe.md](source_probe.md)) | ✅ ECB, FRED. ❌ **Every NSE and NSE Indices site gives no answer to a script** (timeouts for bhavcopy old and new formats, the PR/corporate-actions zip and the index snapshot; even the home pages) | India moves to Yahoo `.NS` plus files you download in a browser (ADR 0013). We do not disguise scripts |
| Treasury.gov | ❌ Its CSV and XML links return 404 (also in a browser). ✅ `https://home.treasury.gov/api/rates/daily_treasury_yield_curve/current.json` works by script: 1 Dec was published 1 Dec 20:46 UTC (10 yr = 5.06) | Daily source = that JSON file; history = FRED |
| Indian bond proxy | LTGILTBEES.NS (Nifty 8-13 yr G-Sec ETF) on Yahoo from 2018-05-11; GILT5YBEES from 2021; NIF10GETF not on Yahoo | LTGILTBEES is the daily proxy; the real index comes from your weekly CSV |
| Yahoo data quality | NIFTYBEES shown 10x too low on 19-20 Dec 2019 | 25% bad-price rule added; 2 prices dropped |
| Iceberg (local SQLite catalog) | ✅ PyIceberg write + read, DuckDB `iceberg_scan` read: 3 rows, sum 6 both ways. Needs `py-io-impl = FsspecFileIO` on Windows | R2 Basin Catalog later, when you set up the account |
| Spark 4.1.4 + Iceberg 1.11.0 | ✅ `scripts/spark_iceberg_check.py` in `apache/spark:4.1.4-python3`: wrote and read 3 rows, sum 6, 1 snapshot. The package must be passed at launch: `spark-submit --conf spark.jars.ivy=/tmp/.ivy --packages org.apache.iceberg:iceberg-spark-runtime-4.1_2.13:1.11.0` | Version pin confirmed |
| Docker memory cap | `C:\Users\user\.wslconfig` `memory=3GB`; Docker now reports 3.05 GB total | Docker can no longer hold 4+ GB of laptop RAM |
| Kill-shot ([killshot.md](killshot.md)) | 3,110 test days, **56 breaches vs ~31 expected**, Kupiec p < 0.001; 250-day windows: 57% green, 32% yellow, 11% red | The pipeline works end to end. Plain HS VaR is rejected, which is the problem Canary's better methods must solve. Not a research result (Yahoo stand-in data, 2 assets) |

**Still to do by you (any time before Phase 1 ends):** a Tiingo key into `.env`; a Cloudflare R2 bucket + Basin Catalog + API token into `.env`; the Nifty 10 yr G-Sec index CSV from 2011 (browser download from niftyindices.com); a handful of NSE bhavcopy files for the cross-check.
