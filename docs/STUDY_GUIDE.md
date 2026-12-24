# Canary Study Guide

**What this is:** your map for learning Canary from its code. It is written in simple terms and updated at the end of every phase.
**Status:** Phases 0-6 and 8-11 done. Phase 7 (live run) is collecting 10 runs in a row. Phase 12 (dashboard) is [live](https://canary.alanchrist.workers.dev). Phase 13 (release) is built. Phase 14: the script and interview pack are written; the video is not recorded.

## 1. How to study this project
1. Read [ARCHITECTURE.md](ARCHITECTURE.md) sections 1-3. They explain what Canary does and why.
2. Read the [ADRs](adr/) in order. Each one explains a single choice and why it was made.
3. After each phase, open the files listed for it below. Read the summary at the top of each file first, then the line-by-line comments.
4. Run that phase's command yourself and compare what you get with `docs/results/`.

### Starting from zero
**You need:** basic Python (functions, lists, dictionaries) and simple statistics (average, percentage). Everything else is explained in the comments or in section 2.

Go from easy to hard. Read one row, run its test, then change one number and see which test fails. Undo the change before you go on.

| Step | Read | You learn | Check yourself with |
|---|---|---|---|
| 1 | The [live page](https://canary.alanchrist.workers.dev), then `src/canary/killshot.py` | The whole idea in one small file | `uv run pytest tests/test_phase0.py` |
| 2 | `src/canary/shock.py` | A small file of pure maths, with a copy in the browser | `uv run pytest tests/test_site.py` |
| 3 | `src/canary/bond.py`, `src/canary/portfolio.py` | How holdings and prices become daily profit and loss | `uv run pytest tests/test_portfolio.py` |
| 4 | `src/canary/bronze.py`, `src/canary/silver.py` | How raw downloads become clean tables | `uv run pytest tests/test_bronze.py tests/test_silver.py` |
| 5 | `src/canary/risk/methods.py` | The seven methods, from simplest to hardest | `uv run pytest tests/test_risk.py` |
| 6 | `src/canary/backtest/stats.py`, then `walk.py` | How to test a forecast fairly | `uv run pytest tests/test_backtest.py` |
| 7 | `src/canary/live.py`, `scripts/daily.ps1` | How a forecast is sealed every day | `uv run pytest tests/test_live.py` |
| 8 | `site/index.html`, `style.css`, `tools.js`, `app.js`, `motion.js`, in that order | How the page draws the results | `uv run python -m http.server 8000 --directory site` |
| 9 | `src/canary/vol.py`, `bench.py`, `stress.py` | Machine learning, Spark and crisis replay | `uv run pytest tests/test_vol.py tests/test_bench.py tests/test_stress.py` |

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
| Position | How many units of each holding the fund owns. |
| Rebalance | Buying and selling back to the target weights (here: first trading day of each month). |
| Duration | Roughly how many % a bond's price falls when its yield rises by 1%. |
| Convexity | The curve in that relationship: big yield moves hurt a little less than duration says. |
| Hypothetical P&L | Yesterday's holdings revalued at today's prices (the Basel backtesting convention). |
| Pre-registration | Writing down the questions and pass rules before seeing any result, so they cannot be bent to fit. |
| p-value | How surprising the result would be if nothing special were going on; below 5% we call it "significant". |
| Multiple testing | Run 21 tests at 5% and about one will fail by luck; Holm-Bonferroni makes each test stricter to stop that. |
| Scoring function (FZ0) | One number that rates a VaR+ES forecast against the real loss; lower is better. |
| Diebold-Mariano | Tests whether one method's average score is really lower than another's, or just luck. |
| Historical Simulation | Replay the real past days on today's holdings and read the loss quantile. |
| EWMA | A volatility average where yesterday counts 6% and older days fade by 0.94 each day. |
| Student-t | A bell-like curve with fatter tails; fewer degrees of freedom = fatter tails. |
| Filtered Historical Simulation | Past shocks divided by their volatility then, multiplied by today's volatility. |
| Cholesky decomposition | Splits a covariance matrix into L·Lᵀ so random numbers can be made correlated. |
| Component VaR | Each holding's share of total VaR; the shares add up to the total. |
| Kupiec POF test | Are there about as many breaches as the VaR level promises (1% of days)? |
| Christoffersen independence | Does a breach make another breach tomorrow more likely (clustering)? |
| Basel traffic light | Breaches per year at 99%: 0-4 green, 5-9 yellow, 10+ red. |
| Acerbi-Szekely Z2 | Checks ES: are the losses beyond VaR, on average, as big as ES said? Below −0.70 = ES too small. |
| Newey-West variance | A standard error that allows today's score to be related to yesterday's. |
| Clopper-Pearson interval | The exact range the true breach rate could be in, given the breaches we saw. |
| Sealed forecast | A forecast committed to git before its outcome exists; the commit time is the proof. |
| Cron | A schedule in five fields (minute hour day month weekday); `30 1 * * 2-6` = 01:30 UTC Tue-Sat. |
| Secret | A password or token kept outside the code (`.env` locally, Actions secrets on GitHub). |
| Late source | A market was open on day T but its value for T has not arrived; the run stops rather than guess. |
| Exchange calendar | The official list of days an exchange trades, so a holiday is not mistaken for missing data. |
| Idempotent run | Running the same day twice gives the same files: sealed files are never rewritten, scores are rebuilt. |
| GARCH(1,1) | Tomorrow's variance = a constant + a share of today's squared move + a share of today's variance. |
| LightGBM | Many small decision trees added one after another, each fixing the last ones' mistakes. |
| Data leakage | The model sees something it could not have known at forecast time; the test changes the future and checks nothing moves. |
| In-sample vs out-of-sample | How well a model fits the days it learned from vs new days; flexible models look better in-sample than they are. |
| Calibration | Turning a model's raw output into the right scale (here, log of a move into a volatility). |
| One-sided test | Asks "is A better than B?", not "are they different?"; the keep-ML rule uses one. |
| Holdout (locked window) | Data kept unseen until every choice is frozen, then used once to check the result honestly. |
| Freeze by commit hash | The exact code version that produced a result, so nobody can change the method afterwards unseen. |
| Exact binomial interval | The range of breach rates consistent with the count seen; with few days it is very wide. |
| Partition | A slice of the data that one Spark worker handles; here one per core. |
| Shuffle | Moving data between workers (e.g. for a sort or group-by); often the slowest step. |
| Skew | One partition gets far more work than the others, so everyone waits for it. |
| Broadcast | Sending a small object (here the Cholesky matrix) to every worker once. |
| Lazy evaluation | A Spark DataFrame is a recipe; each action (count, quantile, avg) cooks it again unless you `cache()` it. |
| Crossover | The smallest problem size where the heavier tool (Spark) starts beating the lighter ones. |
| Wilson-Hilferty | A formula that turns a normal draw into an approximate chi-square draw. It fails in the far tail, so the DuckDB benchmark uses a table of exact quantiles instead. |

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

### Phase 3 (portfolio, positions, P&L)
| File | What it does | Read it for |
|---|---|---|
| `src/canary/bond.py` | Prices a bond from its yield, plus duration and convexity; turns the daily DGS10 yield into a 10-year total-return index | Bond maths in ~50 lines |
| `src/canary/portfolio.py` | INR price table for every holding, monthly rebalance, the bond-gap and delisting rules, daily hypothetical P&L; writes `gold.*` | How a fund's P&L is made |
| `src/canary/reconcile.py` | Writes 10 random days into an Excel file with live formulas, makes Excel recalculate, compares with Python | Independent checking |
| `config/universe.toml` `[portfolio]` | NAV, start day, weights, which ETF takes a delisted stock's money | Changing the fund |
| `tests/test_portfolio.py` | Bond price and duration vs textbook examples, rebalance days, P&L adds up, delisting, the bond bucket | The Phase 3 promises |
| `docs/adr/0014-holdings-and-weights.md` | The 8 stocks with their dated 2006 sources, final weights, known limits | Why these stocks |

**Flow:** `canary gold` → read `silver.prices` and `silver.series` (stop before the locked window) → wide INR price table + the US 10-year index (DGS10 → `bond.total_return_index` × USD/INR) → rebalance days → `build_positions` (units = weight × NAV ÷ price at that close) → `hypothetical_pnl` (units held at the close of T-1 × price change on T) → `gold.prices_inr`, `gold.ust10y`, `gold.positions`, `gold.pnl_hypothetical`. Then `canary reconcile` → [the reconciliation](results/pnl_reconcile.md).

**Lessons from Phase 3:**
- **Pick stocks with old information only.** The 8 stocks are the 4 largest in dated 2006 tables, not today's winners. Citigroup is in the list because in 2006 it really was one of the largest companies.
- **Units, not weights, carry over.** Between rebalances the weights drift as prices move; the units stay fixed. P&L is units × price move.
- **The 10-year bond:** each day we "hold" a fresh par 10-year. Its return = price change from the yield move (about −duration × change in yield) + one day of coupon.
- **A missing bond is held as cash, and the report says so.** Until LTGILTBEES has 500 days of returns (May 2020, ADR 0016) there is no usable daily Indian bond price, so that 15% earns 0% until your G-Sec index CSV arrives.
- **"Header only" is also empty.** Yahoo sent Citigroup 2022 as a file with just the column names ("possibly delisted"). The bronze guard now treats header-only files like empty ones, so they are never cached.
- **Check with a second, independent tool.** Excel recalculates the P&L from raw inputs with its own formulas, so a bug in the Python would show up as a gap.

### Phase 4 (pre-registration)
| File | What it does | Read it for |
|---|---|---|
| `docs/results/questions.md` | Freezes Q1-Q3: methods and windows, every test and pass rule, Holm correction, the Q2 keep-ML rule, the Q3 grid, and what we never claim | The rules every later result is judged by |
| `tests/test_prereg.py` | Fails if a required part of the file is deleted | Guarding the promise |

**Flow:** no code runs. The file is committed first; Phase 6 results must have later commit times than it.

**Lessons from Phase 4:**
- **Decide the rules before the results.** If you choose the test after seeing the numbers, you can always find one that "passes".
- **Gate, then score.** A method must first get the breach count and clustering right; only then does the lowest FZ0 score win.
- **Same level for a joint score.** FZ0 needs VaR and ES at the same level, so methods also give VaR 97.5% for scoring; coverage tests still use VaR 99%.
- **"No gain" is a valid answer.** ML is kept only if it is clearly better, so a negative Q2 result is still a result.
- **Changes later are allowed but labelled.** Anything changed after this file is reported as post-hoc.

### Phase 5 (risk methods)
| File | What it does | Read it for |
|---|---|---|
| `src/canary/risk/methods.py` | M1-M6 behind one interface (`METHODS[name](as_of, positions, history)`), EWMA, t fit, component VaR, lock guard | How each method turns history into VaR and ES |
| `src/canary/risk/run.py` | Loads gold tables, runs all 7 variants on one day, logs to MLflow, writes the table and the M6 convergence chart | Plumbing from data to report |
| `tests/test_risk.py` | Textbook values, ES ≥ VaR, 2× holdings = 2× VaR, components add up, no look-ahead, lock guard | What "correct" means |
| `docs/adr/0015-risk-conventions.md` | Return type, quantile rule, zero mean, EWMA start, t scaling, component method | The small choices questions.md left open |
| `docs/results/risk_one_day.md`, `m6_convergence.png` | All methods for 2024-12-31; M6 VaR vs scenario count | The Phase 5 result |

**Flow:** `canary risk 2024-12-30` → gold prices → simple returns → holdings at that close → each method → table + MLflow runs → 20 seeds × 10 sizes of M6 → chart.

**Lessons from Phase 5:**
- **One interface, many methods.** The backtest will only call `METHODS[name]`, so it can never treat one method specially.
- **Fat tails show up.** M4 and M6 (t, ν ≈ 8) give the highest VaR 99%; the normal methods give ES 97.5% almost equal to VaR 99%.
- **Monte Carlo needs enough scenarios.** At 1,000 scenarios seed-to-seed VaR swings about ±10%; at 100,000 it is within about 1% of the closed form.
- **Diversifiers can have negative component VaR.** Bonds and XOM sometimes reduce total risk under HS.
- **Guard the target day, not just the data.** A forecast made on 2024-12-31 is a forecast for a locked day, so it is refused.

### Phase 6 (walk-forward backtest)
| File | What it does | Read it for |
|---|---|---|
| `src/canary/backtest/stats.py` | Kupiec, Christoffersen, traffic light, Z2, FZ0, Diebold-Mariano, Holm, each written by hand | The maths of every test in 1-3 lines |
| `src/canary/backtest/walk.py` | Walks day by day over 2013-2024, scores every method, applies the gate, writes tables, charts and MLflow runs | How a fair backtest is run |
| `tests/test_backtest.py` | Basel 1996 table, Kupiec regions, hand-worked sums, Z2's −0.70 by simulation, no look-ahead, lock guard | Proof each test matches the textbook |
| `docs/adr/0016-backtest-conventions.md` | Small choices plus the bond amendment | Why the fund changed before any result was seen |
| `docs/results/backtest_dev.md`, `backtest_breaches.png`, `backtest_yearly.png` | The Q1 development result | The Phase 6 result |

**Flow:** `canary backtest` → gold returns, units, prices, losses → for each day T: holdings at the close of T−1 + returns up to T−1 → all 7 methods → forecast vs real loss → per method: breaches, Kupiec, Christoffersen, yearly traffic light, Z2, FZ0 → Holm over 21 p-values → gate → winner by FZ0 → DM against other passers → `gold.forecasts`, `gold.backtest_results`, MLflow, report, charts.

**Lessons from Phase 6:**
- **A backtest finds data problems first.** The first run stopped at June 2018: the fund bought a bond ETF with 3 weeks of history. The fix (wait for 500 days) was chosen before any result was seen and is labelled post-hoc.
- **Most methods fail on clustering, not on count.** M1b and M5 have about the right number of breaches but they bunch together (2015, 2018, 2020), so the independence test rejects them.
- **Fat tails + fast volatility win.** Only M4 and M6 (EWMA + Student-t) pass the gate; M4 wins by FZ0 but is not significantly better than M6 (DM p = 0.13).
- **Slow windows react late.** HS and the 500-day normal method go red in 2020 because their VaR rises only after the COVID crash is in the window.
- **Write the test, then check it against a book.** The Basel table, Kupiec's regions and Z2's −0.70 all came out of our own code.

### Phase 7 (daily live run)
| File | What it does | Read it for |
|---|---|---|
| `src/canary/live.py` | The daily job: data day, calendars, fetch with retries, late-source check, build, score, seal, self-check, alerts; also `record` (weekly) and `t_refit` (monthly) | How a production job decides "go" or "stop" |
| `src/canary/alerts.py` | Opens one GitHub issue per problem title (or logs it without a token) | How problems reach you |
| `scripts/daily.ps1`, `.github/workflows/daily.yml` | Laptop runner (Task Scheduler) and the Actions twin (off until R2) | Scheduling, commit as AlanChrist-A |
| `airflow/dags/rebuild.py`, `weekly_backtest.py`, `retrain.py` | Heavy or periodic jobs for Airflow in Docker | Which job runs when |
| `tests/test_live.py` | Calendars, lock rule, Treasury fill-in, uncached partial files, scoring, missed-run check, broken-source alert | What "safe to run every day" means |
| `docs/adr/0017-daily-live-run.md` | Every Phase 7 choice | Why it runs where and how it does |
| `docs/results/live/` | Sealed forecasts, scores, latest, t refit log | The live record |

**Flow:** `canary daily` → data day T = last weekday before today (IST) → both markets shut? stop → fetch Dec 2026..T per source (3 retries) → late-source check with exchange calendars → silver (GX) → `live.*` gold through T → score sealed forecasts whose next trading day has a loss → issues for breach / mismatch / missed day → seal `forecasts/T.json` if it does not exist → `latest.json`.

**Lessons from Phase 7:**
- **FRED is a day late.** DGS10 for Wednesday appears on Thursday afternoon, after a 07:00 IST run, so Treasury's same-evening file fills the gap.
- **A cached incomplete download is a trap.** If the 07:00 file lacks day T, keeping it would make every rerun reuse it, so it is not cached.
- **Holiday lists run out.** exchange_calendars records Indian holidays only to 2026, so 2027 needs a package update.
- **Live needs locked data as input.** A 500-day window in December 2026 is entirely locked, so "inputs only" is written down and guarded.
- **Rerun = no change.** The second run of 2026-12-10 produced byte-identical files.
- **Sealed means before the outcome.** A test run at 16:00 IST forecast a day on which India had already closed, so that forecast was thrown away; the record starts with a 07:00 run.
- **A late run must not seal.** If the laptop wakes after India opens, the job scores old forecasts but does not save a new one, so that day stays blank.

### Phase 8 (Q2 volatility study)
| File | What it does | Read it for |
|---|---|---|
| `src/canary/vol.py` | Portfolio returns at tonight's holdings, LightGBM features, GARCH and LightGBM forecasts, M5 as portfolio FHS, the keep-ML rule, the results page | How a volatility model plugs into VaR |
| `tests/test_vol.py` | Leakage tests (future changes, US VIX lag), GARCH sanity, VaR scales with sigma, keep rule | How to prove a model cannot see the future |
| `docs/adr/0018-q2-volatility-study.md` | Every Phase 8 choice, the result and the diagnosis | Why ML lost |
| `docs/results/q2_volatility.md` | The comparison table and decision | The answer to Q2 (development window) |

**Flow:** `canary q2` → for each day 2013-2024: tonight's holdings → portfolio returns → GARCH (up to 1,000 days to the refit day) and LightGBM (2011 to the refit day) forecast tomorrow's sigma → M5 portfolio FHS with that sigma → Phase 6 tests and gate → keep-ML rule → `q2_volatility.md`, `gold.q2_forecasts`.

**Lessons from Phase 8:**
- **"No gain" is a result.** LightGBM breached 156 times against 31 expected; the pre-registered rule says no gain from ML, and that is reported as is.
- **Calibrate on unseen data.** The scale factor measured on the training rows was 1.56 where new data needed 2.33, because the trees fit their training days too well.
- **Trees cannot extrapolate.** In March 2020 LightGBM forecast 0.4% while GARCH forecast 2.2%: trees never predict beyond what they were trained on.
- **Do not fix after looking.** Out-of-fold calibration might help, but trying it now would be tuning on the result, so it is only noted.
- **The baseline can fail too.** M5+GARCH has the right breach count and Z2 but its breaches cluster, so it also fails the gate.
- **Check thread settings.** LightGBM ran 20 times faster on one thread for small data, with identical trees.

### Phase 9 (open the locked window once)
| File | What it does | Read it for |
|---|---|---|
| `src/canary/locked.py` | Refuses a second opening or uncommitted code, logs the opening first, unlocks the guards for this run only, runs Q1 and Q2 on 2025-01 to 2026-11, writes the verdict | How a one-shot holdout test is made trustworthy |
| `src/canary/config.py` | `OPEN`: the single switch every lock guard checks | Why no other command can read a locked day |
| `tests/test_locked.py` | Second opening refused, dirty tree refused, guards shut by default | How to test a run-once command without running it |
| `docs/adr/0019-locked-window-opening.md` | The Phase 9 choices, written before opening | The rules the opening followed |
| `docs/results/locked_log.md` | One line per opening (there is exactly one) | Proof it ran once |
| `docs/results/locked_verdict.md` | The final Q1 and Q2 answer, failures included | The project's headline result |

**Flow:** `canary open-locked` → refuse if already opened or code uncommitted → log "Opened" with the commit hash → `config.OPEN = True` → `locked.*` positions and P&L through 2026-11-30 → all 7 methods and both Q2 variants walked over the window → same tests and gate → lock again → `locked_verdict.md`, `locked.forecasts`, "Finished" line in the log.

**Lessons from Phase 9:**
- **M4 held up.** The development winner (EWMA + Student-t) still passes the gate: 6 breaches in 497 days against 5.0 expected.
- **Others changed places, and that is not a re-ranking.** M1a, M3, M5 and M6 also pass here and M1b and M2 fail on clustering; the rule asks only about M4, so nothing is re-chosen.
- **ML still loses.** M5+LGBM breached 13 times against 5 expected and failed the gate; the locked days agree with "no gain from ML".
- **Two years prove little.** M4's breach-rate interval is 0.44% to 2.61%, so the locked test can catch a bad method but cannot prove a good one.
- **Log before you look.** The opening line is written before any number exists, so even a crash would count as the one opening.
- **Dry-run on seen data.** The report code was tried on late 2024 first, so no bug could waste the single opening.

### Phase 10 (Q3 Spark benchmark)
| File | What it does | Read it for |
|---|---|---|
| `src/canary/bench.py` | Builds the inputs, runs NumPy and DuckDB cells in child processes, starts Spark cells in Docker, watches time and RAM, applies the frozen rules, writes the report and chart | How to benchmark fairly: same workload, same RAM cap, warm-up, median of 5 |
| `bench/spark_mc.py` | The M6 simulation in PySpark: `spark.range` + `mapInArrow`, NumPy inside each worker; `--tuned` caches the losses | A Spark job that runs Python on every partition |
| `docker/spark.Dockerfile` | The pinned Spark 4.1.4 image plus numpy, pyarrow and pandas | Why mapInArrow needs all three |
| `tests/test_bench.py` | DuckDB matches NumPy; skip, correctness and crossover rules | Testing a benchmark's rules without running it |
| `docs/adr/0020-q3-benchmark.md` | Engine style, RAM cap, cut-off, the 12-holding correction | The choices behind the numbers |
| `docs/results/q3_benchmark.md` | Every cell, the answer, the bottleneck before/after | The Q3 result |

**Flow:** `canary bench` waits for the charger, spare CPU and enough free RAM, runs one cell at a time and saves each finished one, so it can stop and resume → `canary bench --report` → `q3_benchmark.md`, `q3_benchmark.json`, `q3_crossover.png`.

**Result:** with the real fund's 12 assets, NumPy beat Spark at every size. With 100 or 1,000 assets, Spark won from 1 million scenarios.

**Lessons from Phase 10:**
- **Ask why the winner won.** At 1,000 assets Spark won because NumPy ran out of its 3 GB, not because Spark was faster. NumPy in smaller batches was not tested.
- **Look at the chart, not only the table.** Colours were given out in drawing order, so where DuckDB had no points, Spark was drawn in DuckDB's colour. Each engine now has a fixed colour.
- **A busy machine gives wrong timings.** The first try ran beside other containers, so it was thrown away. Now a cell starts only when CPU, RAM and power allow it.
- **A flaky test can be a real bug.** The DuckDB engine used a chi-square shortcut that rarely gave a value near 0, which blew up ES. CI failed once, and repeating the run 40 times showed why.
- **Save after every cell.** A long benchmark on a laptop will be interrupted, so each finished cell is kept.

### Phase 11 (Crisis Replay + stress)
| File | What it does | Read it for |
|---|---|---|
| `src/canary/stress.py` | Applies the returns of five past crises to tonight's holdings, compares the losses with VaR and ES, writes the report, chart and `stress.json` | The difference between a 1-day number and a crisis |
| `src/canary/shock.py` | What-if P&L from position values and sensitivities, with no imports | Beta, duration and convexity in 10 lines |
| `tests/test_stress.py` | Replay, shocks, beta and bond repricing against hand-worked numbers | How to check finance maths |
| `docs/adr/0021-crisis-replay.md` | Dates, shocks and data choices, fixed before any number | What each choice hides |
| `docs/results/crisis_replay.md` | The result tables | The headline: 2008 costs 25.5% of the fund |

**Flow:** `canary stress` → newest sealed forecast (VaR, ES, date) → value of each holding that day → each crisis: past returns × tonight's values → shocks from betas and duration → report, chart, `stress.json`.

**Lessons from Phase 11:**
- **VaR is not a worst case.** The worst 2008 day was 7.4 times tonight's VaR.
- **A stronger rupee hurts this fund,** because it holds dollar assets.
- **Say what is missing.** The Indian bond has no price before 2018, so it is assumed not to move, and the report says so.
- **A good rule can be wrong elsewhere.** The "drop moves above 25%" data check would have deleted Citigroup's real 2008 moves, so it is not used there.

### Phase 12 (dashboard)
| File | What it does | Read it for |
|---|---|---|
| `src/canary/site.py` | `canary site` writes the page's data from stored results | How 4 tables become one small file |
| `site/index.html`, `site/style.css` | The text and the look of the page | A page with no framework |
| `site/app.js` | Draws the record, the methods, the crisis chart and the sliders | SVG charts by hand |
| `site/motion.js` | The scroll story, the "draw your own line" game, the moving borders | One scroll listener that drives everything |
| `site/tools.js` | Small helpers both files share | Money and date formats in one place |
| `site/_headers`, `cloudflare/wrangler.jsonc` | Security rules for the page, and which folder is published | What a visitor's browser may load |
| `site/shock.js` | The slider formula, a copy of `shock.py` | How little maths runs live |
| `tests/test_site.py` | Page numbers equal the reports; both shock formulas agree; no price is published | Testing a page without a browser |
| `docs/adr/0022-dashboard-on-cloudflare.md` | Why a static page replaced Streamlit | The trade-offs |

**Flow:** Iceberg forecasts + reports → `canary site` → `site/results/*.json` → the page. The newest forecast and live scores come straight from GitHub.

**Lessons from Phase 12:**
- **Ask what must run live.** Only one formula did, so shipping Python to every visitor was a waste.
- **Two copies of a formula need a test.** The test runs the browser file in Node and compares it with Python.
- **Draw the data, not a summary of it.** 3,607 lines show the clusters in 2015, 2018 and 2020 that a single "35 breaks" hides.
- **Publish sensitivities, not prices.** The sliders need only position values, betas and duration, so no licensed data leaves the laptop.
- **Show stale data as stale.** The page gives the forecast's date, and says so when runs were missed.
- **Let people try it.** Guessing a limit and watching a real year break it explains Value at Risk faster than a definition.
- **Measure before you speed up.** One guess made the dots slower. A profile showed the real cost, and fixing that gave a steady 60 frames a second.

### Phase 13 (release)
| File | What it does | Read it for |
|---|---|---|
| `.github/workflows/ci.yml` | Lint and all tests on a clean Linux machine for every push | What "works on my machine" misses |
| `docker/compose.yaml` | Airflow, plus the build of the Spark image | Local-only ports, memory limits, profiles |
| `canary up` / `canary down` | Start and stop Canary's own containers | One project name keeps other projects safe |
| `docs/INTERVIEW.md` | Phase 14: 60-second pitch, questions and the demo script | Say it out loud |

## 4. How to review the code
- Does every line have a true, simple comment?
- Does any code read data dated after the forecast date (look-ahead)?
- Does any code touch the locked window without the guard?
- Are all money values in INR, and is FX converted in one place only?
- Do the tests cover the rule this file protects?

## 5. How to change things safely
- Settings live in `config/universe.toml`. Never change `config/locked.toml`: it holds the dates of the locked window.
- To add a risk method, write one function in `src/canary/risk/methods.py` with the inputs `(as_of, positions, history)`, and add it to `METHODS` at the bottom of that file. The seven there now are frozen, because the published results depend on them. A new method can only be judged on 2013-2024: the locked window has been used.
- `__init__.py` files are nearly empty. They only tell Python that a folder is a package.
- To add a data source, add a fetch and a parse function in `src/canary/bronze.py`, one line in `SOURCES`, and its keys in `config/universe.toml`.
