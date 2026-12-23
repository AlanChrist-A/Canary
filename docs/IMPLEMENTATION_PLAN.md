# Canary: Implementation Plan

**Status:** approved by the user on 2026-12-01. **Phase 0 done on 2026-12-02** (results in `docs/results/data_sources.md` §4). **Phase 1 done on 2026-12-04** ([row counts](results/bronze_counts.md); downloads are one file per year instead of `fetch(day)`, to avoid ~4,000 requests per symbol). **Phase 2 done on 2026-12-05** ([mismatch report](results/source_mismatches.md); the cross-check is ECB vs Yahoo USD/INR because Yahoo is now the main price source; the NSE bhavcopy reader is tested on sample files and joins your real files when they arrive). **Phase 3 done on 2026-12-10** ([reconciliation](results/pnl_reconcile.md): 10 random days match Excel to well under ₹1; stocks, weights and the bond gap in ADR 0014). **Phase 4 done on 2026-12-10** ([questions.md](results/questions.md), committed before any forecast or backtest exists). **Phase 5 done on 2026-12-10** ([all methods on one day](results/risk_one_day.md), [M6 convergence](results/m6_convergence.png), conventions in ADR 0015). **Phase 6 done on 2026-12-10** ([Q1 development results](results/backtest_dev.md), [breach charts](results/backtest_breaches.png); conventions and the bond amendment in ADR 0016). **Phase 7 built on 2026-12-10** (`canary daily` on the laptop's Task Scheduler until R2 is ready; a test run at 16:00 IST on 2026-12-10 came after India's close on its target day, so it was discarded; the first sealed forecast comes from the 2026-12-11 07:00 run; choices in ADR 0017). Its "done when" needs 10 real runs in a row, so it was due about 2026-12-24; runs were missed after 2026-12-10, so the count restarts. **Phase 8 done on 2026-12-10** ([Q2 results](results/q2_volatility.md): no gain from ML on 2013-2024; choices and diagnosis in ADR 0018). **Phase 9 done on 2026-12-10** ([final verdict](results/locked_verdict.md): opened once at commit a516d69; M4 still passes the gate, Q2 stays no gain from ML; choices in ADR 0019). **Phase 10 done on 2026-12-23** ([Q3 results](results/q3_benchmark.md): Spark never wins for the 12-asset fund, and wins from 1 million scenarios at 100 and 1,000 assets; choices in ADR 0020). **Phase 11 done on 2026-12-22** ([Crisis Replay](results/crisis_replay.md), ADR 0021). **Phase 12 done on 2026-12-22**: [live dashboard](https://canary.alanchrist.workers.dev) on Cloudflare (ADR 0022). **Phase 13 built on 2026-12-22**: CI, Compose, README, ADR review. **Phase 14**: [interview pack and demo script](INTERVIEW.md) written; the video is yours to record. Still waiting on you: a GitHub token for issues (GH_TOKEN in .env), Tiingo key, Cloudflare R2 + Basin Catalog, the G-Sec index CSV, a few NSE bhavcopy files.
**Rules:** follow [BUILD_RULES.md](BUILD_RULES.md). Every code file has a simple comment on every line, and [STUDY_GUIDE.md](STUDY_GUIDE.md) is updated every phase.
**Order [Decided]:** the core comes first, and extras are picked one at a time after Phase 14. The project counts as finished after any core phase from 9 onwards.
**Pace:** you manage the timeline. Each phase ends with a "✅ Done when" check.

## Build order at a glance

| # | Phase | Main new skill |
|---|---|---|
| 0 | Setup + kill-shot: sources, RAM, R2 catalog, first VaR | Checking feasibility before building |
| 1 | Bronze ingest + 2011-2026 backfill (Airflow) | Idempotent ingestion, Airflow, Iceberg |
| 2 | Silver: cleaning, corporate actions, calendars, FX, checks | Data quality, Great Expectations |
| 3 | Portfolio, positions, bond pricer, hypothetical P&L | Finance data modelling |
| 4 | Pre-registration: lock the questions | Experiment design |
| 5 | Risk methods M1-M6 + component VaR | Risk statistics, MLflow |
| 6 | Walk-forward backtest engine (2013-2024) | Model validation |
| 7 | Daily live run + sealed forecasts + alerts | CI/CD scheduling, operations |
| 8 | Q2: GARCH vs LightGBM volatility | Leak-free ML |
| 9 | Open the locked window once: final verdict | Honest evaluation |
| 10 | Q3: Spark benchmark | Spark tuning |
| 11 | Crisis Replay + stress scenarios | Stress testing |
| 12 | Public dashboard + shock sliders | Data on the web |
| 13 | Hardening + first public release | Packaging, CI |
| 14 | Demo video + interview pack | Explaining it |
| 15+ | Extras, one per phase (chosen later) | — |

**Why the live run comes early (Phase 7):** a 99% VaR breach happens only about 2-3 times a year, so the live track record needs as many months as possible. It starts as soon as the methods and backtests exist.

---

## Phase 0: Setup + kill-shot
**Terms:** **VaR** ("on 99% of days we should not lose more than this"), **P&L** (profit and loss), **backtest** (comparing past forecasts with what really happened), **kill-shot** (a quick test that could stop the project before we invest in it).

**Tasks:**
- Set up the repo skeleton, uv with Python 3.12, the empty `canary` CLI, MIT LICENSE and `config/locked.toml` (2025-01-01 to 2026-11-30).
- Test **every** data source in ARCHITECTURE §5.1. Check that it can be downloaded by script, how far back it goes, how late it arrives, rate limits and terms. Record what we may publish.
- Find a daily free Indian bond-yield source. If one exists, note it for a later extra.
- Create the R2 bucket and Basin Catalog. Write and read one Iceberg table from both PyIceberg and DuckDB.
- Measure Docker RAM for the Airflow standalone container and for a Spark container, one at a time.
- Confirm PySpark 4.1.4 + iceberg-spark-runtime-4.1_2.13:1.11.0 write and read one Iceberg table.
- Run a plain-Python kill-shot: 99% historical VaR for a 2-asset proxy (Nifty ETF + S&P ETF in INR), backtested on 2013-2024.

**✅ Done when:** `docs/results/data_sources.md` has a table of each source with its status, history, lag, limits and terms. The RAM numbers are written down. The Iceberg round-trip works. One chart shows daily losses against the VaR line. If a must-have source fails, we stop and decide together.

## Phase 1: Bronze ingest + backfill
**Terms:** **bronze** (raw data exactly as received), **idempotent** (running twice changes nothing), **backfill** (loading past days), **DAG** (Airflow's list of steps and their order).

**Tasks:** write one module per source, behind a shared `fetch(day) -> rows` shape. Write to Iceberg `bronze.*` tables with `source`, `ingested_at` and `file_hash`, and skip any file hash already loaded. Add the `canary ingest <source> <from> <to>` command, an Airflow `backfill` DAG in Docker, and backfill 2011-01-01 to 2026-11-30. Respect rate limits and cache downloads.

**✅ Done when:** the full backfill finishes, a second run adds 0 rows, and a row-count report per source per year is committed.

## Phase 2: Silver
**Terms:** **corporate action** (a split, bonus or dividend that changes the share price), **adjustment factor** (the multiplier that makes old prices comparable), **union calendar** (every day either market traded), **carry forward** (reusing the last price on a holiday), **Great Expectations suite** (a list of data rules checked automatically), **snapshot** (an Iceberg version of a table at one moment).

**Tasks:** type and clean every source. Apply NSE split and bonus adjustments. Build the union calendar with `is_carried_forward` flags and convert to INR. Write GX suites covering no missing keys, prices > 0, no duplicate instrument-days, |daily return| below a sanity cap unless the move is explained, and yields in a plausible range. Build the cross-source check against yfinance with a tolerance [Default 0.5%] and store mismatches in `gold.source_mismatches`.

**✅ Done when:** all GX suites pass. A known split gives a smooth adjusted series, and the July 2024 bhavcopy format change (old file to UDiFF) joins without a gap. The mismatch report is committed. An as-of query on an old snapshot returns exactly the old data.

## Phase 3: Portfolio, positions, P&L
**Terms:** **position** (how much of each asset we hold), **rebalance** (resetting to target weights), **duration** (how much a bond's price falls when yields rise 1%), **convexity** (the curve in that relationship), **hypothetical P&L** (yesterday's holdings revalued at today's prices).

**Tasks:** apply the survivorship-safe holdings rule using a dated 2006 source, then finalise weights and record them in an ADR. Rebalance monthly and keep a versioned `gold.positions` table. Price the US 10-year from yields. Compute daily hypothetical P&L in INR.

**✅ Done when:** 10 random days reconcile with a hand-built spreadsheet to within ₹1, and the bond pricer matches a textbook example.

## Phase 4: Pre-registration
**Tasks:** write `docs/results/questions.md` **before any backtest result exists**. It sets Q1-Q3, the methods and window lengths, every test with its pass rule and significance level, the multiple-testing correction, the Q2 features and "keep ML only if" rule, the Q3 sizes and metrics, and what we will never claim.

**✅ Done when:** the file is committed, and its commit time is earlier than any backtest output.

## Phase 5: Risk methods
**Terms:** **Expected Shortfall** (the average loss on the worst 2.5% of days), **fat tails** (extreme days are more common than a bell curve predicts), **EWMA**, **Student-t**, **Filtered Historical Simulation**, **Monte Carlo**, **Cholesky decomposition** (the maths step that makes simulated moves correlated), **component VaR** (each holding's share of total risk).

**Tasks:** build M1-M6 behind the one interface, plus component VaR. Use fixed seeds, chart M6 convergence, and log every run to MLflow. Property tests check that ES ≥ VaR, that doubling every position doubles VaR, and that component VaRs add up to the total for parametric methods.

**✅ Done when:** all 6 methods run on the same day with the same data, the property tests pass, and the convergence chart is committed.

## Phase 6: Walk-forward backtest engine
**Terms:** **walk-forward** (fit on the past, forecast the next day, step forward), **Kupiec**, **Christoffersen**, **traffic light**, **Acerbi-Szekely ES test**, **scoring function** (one number that rates a forecast), **Diebold-Mariano test** (is one method's score really better?).

**Tasks:** run every method daily over 2013-2024 (2011-2012 is the warm-up for 500-day windows). Write each test ourselves and check it against published textbook examples. Build the lock guard, so that the code refuses dates inside the locked window. Produce the Q1 development results.

**✅ Done when:** the results table and breach charts are committed, each test matches its textbook example, and a unit test proves that the lock guard blocks 2025 dates.

## Phase 7: Daily live run
**Terms:** **cron** (a schedule written as five fields), **secret** (a password stored safely in GitHub), **sealed forecast** (committed before the outcome exists).

**Tasks:** write `canary daily` following ARCHITECTURE §7. Add the `daily.yml` workflow (07:00 IST Tue-Sat) with secrets, retries, the commit as AlanChrist-A, and a GitHub issue plus email on any problem. Add a self-check that the schedule ran yesterday. Add the Airflow DAGs `rebuild`, `weekly_backtest` and `retrain`.

**✅ Done when:** 10 daily runs in a row succeed, a deliberately broken source opens an issue, and a rerun of the same day changes nothing.

## Phase 8: Q2 volatility study
**Terms:** **volatility** (how much prices swing), **GARCH** (the classic model where today's swing depends on recent swings), **data leakage** (the model accidentally sees the future), **point-in-time feature** (only values known at forecast time).

**Tasks:** fit GARCH(1,1) as the baseline. Train LightGBM on lagged features with a time-based walk-forward split. Feed both into M5, then backtest both on 2013-2024 and apply the pre-registered keep rule.

**✅ Done when:** a comparison table and decision note are committed. "No gain" is an acceptable result.

## Phase 9: Open the locked window once
**Tasks:** freeze the final methods by commit hash, then run `canary open-locked`. It runs once and appends to `docs/results/locked_log.md`. It applies all tests to 2025-01-01 to 2026-11-30 and writes the final Q1 and Q2 verdict, failures included.

**✅ Done when:** the verdict report is committed, and the log shows exactly one opening.

## Phase 10: Q3 Spark benchmark
**Terms:** **partition** (a slice of data one worker handles), **shuffle** (moving data between workers, often the slowest step), **skew** (one worker gets far more work than the others), **broadcast** (sending a small table to every worker).

**Tasks:** run the M6 workload in NumPy, DuckDB and PySpark (Docker) at increasing sizes. Record wall time and peak RAM. Use the Spark UI to find one bottleneck, fix it, and measure before and after.

**✅ Done when:** a crossover chart plus a before/after tuning result are committed, and the report says honestly where Spark is the wrong tool.

## Phase 11: Crisis Replay + stress scenarios
**Tasks:** replay historical windows on today's portfolio: 2008 Lehman (without the Indian bond, which has no data before 2011), 2013 taper tantrum, 2016 Indian demonetisation, March 2020 and the 2022 rate shock. Add hypothetical shocks. Compare the worst losses with what VaR and ES predicted.

**✅ Done when:** the Crisis Replay table and charts are in `results/`.

## Phase 12: Public dashboard
**Tasks:** build the pages in ARCHITECTURE §8, including the shock sliders. The page reads only computed results. Deploy to Cloudflare ([ADR 0022](adr/0022-dashboard-on-cloudflare.md)).

**✅ Done when:** a public link works on a phone, and no raw price appears anywhere in the app or the repo (checked by a test).

## Phase 13: Hardening + release
**Tasks:** add the CI workflow (tests and lint), Docker Compose for Airflow and Spark, `canary up` and `canary down`, a README with the architecture diagram, 3-5 ADRs reviewed, a known-limitations list, and a security check that no secrets are in history.

**✅ Done when:** a stranger can follow the README, and CI is green.

## Phase 14: Demo + interview pack
Make a 2-minute video. Be ready to explain: VaR vs ES, why a bell curve underestimates crashes, look-ahead and survivorship bias, the Basel traffic light, why 99% tests need lots of data, GARCH vs LightGBM, Iceberg snapshots, idempotent pipelines, Spark shuffle and skew, and when Spark is the wrong tool.

**✅ Done when:** you can explain every phase in 60 seconds.

## Extras (pick one at a time after Phase 14) [Default list]
Options and Greeks · cloud Spark run (AWS EMR Serverless or Databricks Free) with Terraform · daily India yield-curve bond pricing (if Phase 0 finds a source) · AI daily risk note (LLM text, every number checked against the results) · liquidity-adjusted VaR · an Iceberg data-contract and schema-change drill.
