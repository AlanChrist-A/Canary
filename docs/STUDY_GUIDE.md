# Canary Study Guide

**What this is:** your map for learning Canary from its code. It is written in simple terms and updated at the end of every phase.
**Status:** planning only. No code exists yet.

## 1. How to study this project
1. Read [ARCHITECTURE.md](ARCHITECTURE.md) sections 1-3. They explain what Canary does and why.
2. Read the [ADRs](adr/) in order. Each one explains a single choice and why it was made.
3. After each phase, open the files listed for it below. Read the summary at the top of each file first, then the line-by-line comments.
4. Run that phase's command yourself and compare what you get with `docs/results/`.

## 2. Key ideas in one line each
| Idea | Meaning |
|---|---|
| VaR 99% | "On 99 out of 100 days, we should lose less than this." |
| Expected Shortfall 97.5% | "On the worst 2.5% of days, this is the average loss." |
| Backtest | Checking past forecasts against what actually happened. |
| Breach | A day when the real loss was bigger than VaR. |
| Walk-forward | Forecast one day using only the past, then move one day ahead. |
| Look-ahead bias | Accidentally using information from the future. |
| Survivorship bias | Testing only on companies that survived, which makes the past look safer. |
| Iceberg snapshot | A saved version of a table, so we can see exactly what we knew on any date. |
| Idempotent | Running the same step twice gives the same result, with no duplicates. |
| Sealed forecast | A forecast committed publicly before its result exists. |

## 3. Files and how they connect

### Phase 0 (feasibility)
| File | What it does | Read it for |
|---|---|---|
| `pyproject.toml` | Lists packages; `canary = canary.cli:app` makes the `canary` command | How uv installs the project |
| `config/locked.toml` | The locked window, 2025-01-01 to 2026-11-30 | The one place the dates live |
| `src/canary/config.py` | Folder paths + `assert_before_lock(day)`, which raises an error for any locked date | How we stop ourselves cheating |
| `src/canary/sources.py` | Downloads ECB rates and Yahoo prices, caches them in `data/cache/` (private) | USD/INR = (INR per EUR) / (USD per EUR) |
| `src/canary/probe.py` | One plain request per source; writes `docs/results/source_probe.md` | Why NSE is now "by hand" (it never answers scripts) |
| `src/canary/killshot.py` | 50/50 Nifty ETF + S&P ETF fund in INR, 99% HS VaR, Kupiec, traffic light, chart | The whole risk idea in about 150 lines |
| `src/canary/iceberg_check.py` | Writes a 3-row Iceberg table with PyIceberg, reads it back with PyIceberg and DuckDB | What a catalog and a snapshot are |
| `scripts/spark_iceberg_check.py` | The same round-trip inside the Spark Docker image | Spark + Iceberg version pinning |
| `src/canary/cli.py` | Turns each function into a command | Typer basics |
| `tests/test_phase0.py` | 12 tests: lock guard, no look-ahead, Kupiec, zones, FX maths, bad-price rule | What "correct" means for each piece |

**Flow of the kill-shot:** Yahoo prices + ECB FX → drop bad prices (>25% jump) → union calendar (a day either market traded, last price carried over holidays) → daily returns → P&L = ₹100 crore × weighted return → loss = −P&L → VaR(t) = 99th percentile of the previous 250 losses (`shift(1)` = no peeking) → breach if loss > VaR → Kupiec and traffic light.

**Lessons from Phase 0 (good interview stories):**
- **Plain HS VaR fails:** 56 breaches where about 31 were expected. It reacts slowly when calm turns to storm (Feb-Mar 2020), then stays too high for a full year. Later methods (EWMA, FHS) exist to fix exactly this.
- **Yahoo had NIFTYBEES 10x too low on 19-20 Dec 2019.** One bad price made a fake ₹450 crore day. That is why data-quality rules exist.
- **NSE blocks scripts**, and we do not disguise them (ADR 0013).
- **PyIceberg on Windows** needs its fsspec file reader (`py-io-impl`), because the default one breaks `E:/` paths.

### Phase 1 (bronze ingest + backfill)
| File | What it does | Read it for |
|---|---|---|
| `config/universe.toml` | What to download: 4 Yahoo symbols, 2 ECB currencies, 2 FRED series, and the 2011-2026 range | Adding a symbol = one line here |
| `src/canary/catalog.py` | Opens the Iceberg catalog (`CANARY_STORE`, default `.local/`) and makes the `bronze` namespace | One store per machine; R2 later |
| `src/canary/bronze.py` | Download → keep the raw file → SHA-256 → skip if already loaded → parse → add lineage → append to Iceberg | What "idempotent" means in code |
| `airflow/dags/backfill.py` | The same backfill as an Airflow 3 DAG: one mapped task per source, then a report task | Dynamic task mapping, retries |
| `tests/test_bronze.py` | Dates keep their day, blanks stay missing, rerun adds 0, empty downloads are not cached | The Phase 1 promises |

**Flow:** `canary ingest all` → for each source, key and calendar year: raw file in `data/raw/<source>/` (private) → fingerprint → already in `bronze.<source>`? skip : parse + `source`, `file_hash`, `ingested_at` → one Iceberg snapshot. `canary bronze-report` writes [the row counts](results/bronze_counts.md).

**Lessons from Phase 1:**
- **One file per year, not per day.** The plan said `fetch(day)`; that is about 4,000 requests per symbol. A year per file is 16 requests and the same idempotency.
- **Fingerprints make reruns free.** The same bytes give the same hash, so a second run adds 0 rows without comparing any data.
- **Silent failures are the worst kind.** During a network outage Yahoo returned *nothing* instead of an error. The first version cached that empty file, so SPY looked like it had no prices after 2018. Now an empty download is never cached, and any failed year makes the run end with an error after the other years load.
- **Busy servers say 503.** The ECB answered "temporarily unavailable" when asked too fast, so `_get` waits 5, 15, then 45 s and retries. One failing source no longer stops the others; the run just ends with exit code 1, and a rerun fills the gaps.
- **Final run:** 8 keys, 2011-2026, 30,106 rows; a full rerun added 0 rows in under a minute. LTGILTBEES starts in mid-2018 (when the ETF listed).
- **Airflow gets its own store**, because Iceberg writes absolute paths (`E:/...` on the laptop, `/opt/...` in Docker). R2 will be the one shared store later.

### Phase 2 (silver)
| File | What it does | Read it for |
|---|---|---|
| `src/canary/silver.py` | Bronze → USD/INR, instrument prices on the union calendar in INR, yields and VIX; ECB vs Yahoo FX check; writes Iceberg tables | The whole cleaning path in one file |
| `src/canary/quality.py` | Great Expectations suites: no missing keys, prices > 0, one row per instrument-day, daily move under 25%, FX and yields in a plausible range | What "the data is good" means |
| `src/canary/nse.py` | Reads NSE bhavcopy in both formats (old and UDiFF, from 8 Jul 2024), turns NSE split/bonus text into ratios, adjusts old prices | Corporate actions |
| `tests/test_silver.py` | Formats join without a gap, a split gives a smooth series, carry-forward flags, INR maths, a duplicate fails the checks, time travel | The Phase 2 promises |

**Flow:** `canary silver` → read bronze (keep the newest row per key) → `silver.fx` = INR per EUR ÷ USD per EUR → each instrument: drop prices ≤ 0 and >25% jumps (saved in `silver.price_rejects`) → union calendar → carry forward with `is_carried_forward` → × USD/INR for SPY → `silver.prices` → GX checks (stop if any fail) → write tables → `gold.source_mismatches` + [the summary](results/source_mismatches.md).

**Lessons from Phase 2:**
- **Total return, not price.** Silver uses Yahoo's Adj Close (dividends reinvested), because a fund holding the ETF really gets the dividends. The plain close is kept too.
- **Two honest sources disagree.** ECB and Yahoo USD/INR differ by more than 0.5% on about 15% of days. Mostly timing: the ECB fixes at 14:15 CET and Yahoo uses its own close. This is why banks write down which source is "golden".
- **A rejected price still means the market was open.** The calendar is built from every trading day, so a bad price becomes a carried-forward day, not a missing day.
- **Iceberg time travel:** `table.scan(snapshot_id=old)` reads a table exactly as it was. Silver is rebuilt with `overwrite`, and old snapshots stay readable.
- **NSE files:** the reader is built and tested on small sample files. Real files go in `data/manual/bhavcopy/` (licensed, never committed).

## 4. How to review the code
- Does every line have a true, simple comment?
- Does any code read data dated after the forecast date (look-ahead)?
- Does any code touch the locked window without the guard?
- Are all money values in INR, and is FX converted in one place only?
- Do the tests cover the rule this file protects?

## 5. How to change things safely
- Settings live in `config/*.toml` and are marked `CHANGE ME`.
- To add a risk method, add one file in `src/canary/risk/` that follows the shared interface. The backtest picks it up without other changes.
- To add a data source, add a fetch and a parse function in `src/canary/bronze.py`, one line in `SOURCES`, and its keys in `config/universe.toml`.
