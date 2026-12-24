# Canary: Architecture and System Design

**Status:** approved by the user on 2026-12-01. Phase 0 done on 2026-12-02 (NSE source change: ADR 0013). Phase 1 (bronze layer) done on 2026-12-04. Phase 2 (silver) done on 2026-12-05. Phase 3 (portfolio, positions, P&L) done on 2026-12-10 (ADR 0014). Phase 4 (pre-registration) done on 2026-12-10 ([questions.md](results/questions.md)). Phase 5 (risk methods) done on 2026-12-10 (ADR 0015). Phase 6 (walk-forward backtest) done on 2026-12-10 (ADR 0016).
**Rules:** follow [BUILD_RULES.md](BUILD_RULES.md). Every code file has a simple comment on every line.
**Earlier summary:** `CC_DE_AIML/Bank Risk Engine plan.md`. Where it differs from these docs, these docs win.
**Evidence tags:** [Decided] = chosen by you · [Verified] = checked in a primary source · [Verify in Phase 0] = must be checked before we rely on it · [Default] = my proposal, safe to change · [Estimate] = my calculation.

---

## 1. What Canary is

**One line:** a risk engine for a paper ₹100 crore Indian fund holding Indian and US assets. Each morning it forecasts how much the fund could lose on its next trading day. It proves which forecasting method works on years it never saw, and it publishes each forecast before the real result is known.

**The name:** a canary in a coal mine gives an early warning of danger. Canary does the same for a portfolio. [Decided: renamed from Kingfisher]

**The problem it solves:** every trading bank has to answer "how much could we lose on a bad day?" every morning, and regulators check whether those answers were right. That needs clean multi-market data, careful statistics and proof that the forecasts work.

**What makes it different from the many public VaR projects:**
1. **A fair contest.** Six methods are compared using walk-forward tests on 2013-2024 (history starts Jan 2011). A final test window (Jan 2025 to Nov 2026) stays locked until the end and is opened only once.
2. **Sealed live forecasts.** Every morning the forecast is committed to the public repo before the loss is known. Git timestamps prove that nothing was edited after the fact.
3. **Real bank data engineering.** Two markets, two currencies, different trading calendars, corporate actions, late data, a cross-check between two sources, and "as known on that date" history using Apache Iceberg.
4. **An honest compute benchmark.** It measures when Spark actually beats NumPy and DuckDB, instead of assuming it does.

### The three pre-registered questions [Decided in Phase 4: [questions.md](results/questions.md)]
| # | Question | How it is answered |
|---|---|---|
| Q1 | Which risk method gives the most reliable 99% VaR and 97.5% ES for this fund? | Basel traffic light, Kupiec, Christoffersen, an ES backtest and a scoring-loss comparison |
| Q2 | Does LightGBM volatility forecasting beat GARCH **once it is plugged into VaR**? | Same backtests, comparing with and without the ML forecast. A "no gain" result is acceptable |
| Q3 | At what scale does Spark beat NumPy or DuckDB on this hardware? | Measured time and RAM curves, plus one Spark bottleneck fixed |

### In and out of version 1
| In [Decided] | Out (possible extras later) |
|---|---|
| Indian + US stocks, index trackers, an Indian govt bond index, a US Treasury, USD/INR | Options and Greeks, credit risk, intraday data |
| 99% VaR, 97.5% ES, Basel-style backtests | Full FRTB capital calculation, liquidity horizons |
| Daily live run with sealed forecasts | Real trading, investment advice |
| Read-only dashboard with stress shock sliders | Weight sliders that need raw price history online |
| Local Spark benchmark | Cloud Spark run (a possible extra) |

**Never:** real money, trading, investment advice, publishing raw licensed prices, or calling the project "regulation-compliant".

---

## 2. Rules the system must never break (invariants)

1. **No look-ahead.** A forecast for day T+1 uses only data that was known by the morning after day T. Every forecast records the Iceberg snapshot IDs it read.
2. **Sealed forecasts.** A forecast is committed before its outcome exists. It is never edited afterwards. Corrections are added as new rows that point to the old one.
3. **Locked window.** No metric is computed on dates from 2025-01-01 to 2026-11-30 until the Phase 9 command is run. It runs once and writes a log entry. The code refuses otherwise.
4. **Reproducible.** The same inputs, snapshot IDs and seed give the same numbers, byte for byte.
5. **Idempotent pipelines.** Rerunning any day or backfill adds nothing new and changes nothing.
6. **Money in INR.** All portfolio values are in rupees. FX conversion happens in one place only.
7. **Raw licensed data stays private.** Raw data stays in the private R2 bucket and is never committed or published. Only computed results are public.
8. **Tuning stays out of the test window.** Methods, window lengths and parameters are chosen using 2011-2024 data only.

---

## 3. High-level architecture

```
 SOURCES (official = main)                      CHECK SOURCE
 Yahoo .NS (India, ADR 0013) · G-Sec CSV (by hand)  yfinance / NSE files by hand
 Tiingo (US stocks) · Treasury.gov / FRED (yields)        │
 ECB (USD/INR via EUR) · FRED (VIX) · NSE (India VIX)     │
            │                                             │
            ▼                                             ▼
 ┌───────────────── INGEST (Python, idempotent) ─────────────────┐
 │ BRONZE   raw as received + source + ingest time (append-only) │
 │ SILVER   typed, cleaned, split/bonus-adjusted, calendar-       │
 │          aligned, FX-converted · Great Expectations checks ·   │
 │          cross-source mismatch report                          │
 │ GOLD     factor returns · positions by date · hypothetical     │
 │          P&L · forecasts · backtest results                    │
 └──── Apache Iceberg tables on Cloudflare R2 (Basin Catalog) ───┘
            │                          │
            ▼                          ▼
 RISK ENGINE (NumPy/SciPy)       EXPERIMENTS
 6 methods behind one interface  walk-forward backtests · GARCH vs LightGBM
 VaR · ES · component VaR        Spark benchmark · Crisis Replay → MLflow
            │
            ▼
 SEALED FORECAST (results/forecasts/YYYY-MM-DD.json, committed daily)
            │
            ├──► Public web page (site/, reads computed results only)
            └──► Alerts: GitHub issue + email on breach / failure / mismatch

 WHO RUNS WHAT
 GitHub Actions (07:00 IST, Tue-Sat): the light daily step
 Airflow in Docker (your laptop, when RAM is free): backfills, rebuilds, weekly backtest, retrain
 Spark in Docker (your laptop): the Q3 benchmark only
```

### Why it is built this way
| Choice | Reason |
|---|---|
| One INR fund across two markets [Decided] | FX risk appears naturally, and it is a realistic setup for a Bengaluru desk |
| Iceberg [Decided] | Snapshots let us prove "what we knew on that date", which is what a fair backtest needs |
| Basin Catalog, formerly R2 Data Catalog [Decided] | GitHub Actions machines are wiped after each run. Both Actions and the laptop need the same tables, and R2 has no egress fees |
| GitHub Actions daily, Airflow for heavy jobs [Decided] | The laptop is not always on. Airflow adds a resume skill that Hammer Time (Dagster) does not show |
| Official sources first, yfinance as a check [Decided]; India on Yahoo + your NSE downloads (ADR 0013) | Cleaner licences, plus a real bank-style data-quality control. NSE blocks scripts, and we do not evade that |
| NumPy for risk maths, Spark only for the benchmark | The real data is small (about 5,000 days × 15 factors). Using Spark for it would be a rookie judgement |

---

## 4. Components and full stack

| Layer | Tool [status] | Job |
|---|---|---|
| Language | Python 3.12 + uv [Decided] | All code. uv locks exact package versions |
| CLI | `canary` (Typer) [Default] | One command per job: `canary ingest`, `canary backtest`, `canary daily` ... |
| Dataframes | pandas + NumPy + SciPy [Default] | Cleaning and maths. Polars is not needed at this size |
| Table format | Apache Iceberg via PyIceberg [Decided] | Bronze, silver and gold tables, with snapshots and time travel |
| Catalog + storage | Cloudflare R2 + Basin Catalog, formerly R2 Data Catalog (Iceberg REST) [Decided] | Shared tables for the laptop and Actions. Generally available since 1 Oct 2026. Free each month: 1 million catalog operations and 10 GB of R2 storage. Needs an R2 subscription and a linked payment card [Verified 2026-12-01] |
| SQL engine | DuckDB ≥ 1.4 (Iceberg REST attach) [Default] | Ad-hoc SQL and the Q3 benchmark. R2 has an official DuckDB example [Verified] |
| Data quality | Great Expectations (GX Core) [Decided] | Checks on silver and gold. Failures stop the pipeline |
| Orchestration | Apache Airflow 3.4 in Docker (image `apache/airflow:3.4.0-python3.12`) [Decided; 3.4.0 is latest, Verified 2026-12-01] | DAGs for backfill, full rebuild, weekly backtest refresh and retraining. Native Windows is unsupported, so it runs in Docker [Verified] |
| Daily scheduler | GitHub Actions cron `30 1 * * 2-6` (07:00 IST Tue-Sat) [Decided] | The light daily run, the sealed-forecast commit and alerts |
| Statistics / ML | `arch` (GARCH), LightGBM, scikit-learn [Default] | Q2 volatility study |
| Backtest tests | Our own code, checked against textbook examples [Default] | Kupiec, Christoffersen, traffic light, ES test. Writing them ourselves is the learning point |
| Experiment tracking | MLflow, local [Decided] | Every backtest run stores its settings and scores |
| Big compute | PySpark **4.1.x** in Docker (`apache/spark:4.1.4-python3`) + `iceberg-spark-runtime-4.1_2.13:1.11.0` [Decided: local first] | Q3 benchmark only. Pinned to 4.1 because Iceberg has no runtime for PySpark 4.2+ yet (latest PySpark is 4.3.0) [Verified 2026-12-01] |
| Dashboard | Static HTML, CSS and JavaScript on Cloudflare (ADR 0022) | Read-only results plus stress shock sliders. Opens fast and never sleeps |
| Alerts | GitHub issue + email [Decided] | Breach, failed run, source mismatch, late data |
| Tests | pytest + Hypothesis [Default] | Unit tests, property tests (for example ES ≥ VaR) and data tests |
| Packaging | Docker Compose for Airflow + Spark only [Decided] | Postgres, Kafka etc. are not needed |
| Licence | MIT [Decided] | Author AlanChrist-A only |

### RAM budget [Measured 2026-12-01, see results/data_sources.md]
Free RAM today: **3.1 GB** (measured 2026-12-01). The Airflow docs recommend at least 4 GB [Verified].

| Workload | Expected | Rule |
|---|---|---|
| Daily step (on GitHub Actions) | 0 GB on the laptop | Runs in the cloud |
| Risk engine + backtests (Python) | ≈ 0.5-1 GB | Runs anytime |
| Airflow standalone container | **1.17 GB idle (measured)** | Start only after freeing RAM |
| Spark local container | **1.45 GB on 20M rows (measured)** | Never at the same time as Airflow |
| Docker Desktop VM itself | **≈ 4.4 GB held on the laptop (measured)** | Cap it at about 3 GB with `.wslconfig` (Phase 0, needs your OK) and stop Docker after use |

---

## 5. Data design

### 5.1 Sources [Decided plan; every row is checked in Phase 0]
| Data | Main (official) | Check source | Notes |
|---|---|---|---|
| NSE stocks + Nifty 50 ETF | yfinance `.NS`, adjusted, with a 25% bad-price rule (ADR 0013) | NSE bhavcopy files you download monthly in a browser | NSE sites gave no answer to scripts [Verified 2026-12-02]. Redistribution is restricted, so raw data stays private |
| NSE corporate actions | Yahoo adjustment | NSE corporate-actions file, downloaded by you | Same NSE block [Verified 2026-12-02] |
| Indian govt bond | Nifty 10 yr Benchmark G-Sec index (total return): CSV you download weekly from niftyindices.com | Daily proxy LTGILTBEES.NS (Yahoo, from May 2018), marked provisional | Published values start **3 Jan 2011 (= 1000)** [Verified 2026-12-01]. Scripts get no answer from the site [Verified 2026-12-02] (ADR 0013) |
| US stocks + S&P 500 ETF | Tiingo free API key | yfinance | Free tier: 30+ years history, 500 unique symbols/month, 50 requests/hour, 1,000/day, 1 GB/month, internal use only [Verified 2026-12-01] |
| US Treasury yields | Treasury.gov `api/rates/daily_treasury_yield_curve/current.json` (daily), FRED `DGS*` (history) | each other | On 1 Dec, Treasury already had 30 Nov while FRED stopped at 27 Nov [Verified 2026-12-01]. Treasury's CSV/XML links now return 404; the JSON file works by script [Verified 2026-12-02] |
| USD/INR | ECB reference rates: USD/INR = EUR/INR ÷ EUR/USD (official, daily from 2000, fixed 14:15 CET ≈ 18:45 IST) | yfinance `USDINR=X`; FBIL weekly | FRED is weekly and FBIL's public page lags about a week, so both fail a daily run [Verified 2026-12-01] |
| Volatility features | FRED `VIXCLS`, NSE India VIX | — | Q2 features only |

**yfinance:** the check source for US data, and the main source for Indian prices because NSE blocks scripts (ADR 0013). It is unofficial, rate-limited and for personal use [Verified, third-party reports]. Mismatches are flagged, never silently fixed.

### 5.2 Medallion layers (Iceberg namespaces)
| Layer | Contents | Rules |
|---|---|---|
| `bronze` | Each file or API response as rows, plus `source`, `ingested_at` and `file_hash` | Append-only. Never edited |
| `silver` | Clean daily prices and yields per instrument, adjustment factors, calendar flags (`is_carried_forward`), INR values | Rebuilt from bronze. GX checks must pass |
| `gold` | `factor_returns`, `positions` (as-of, versioned), `pnl_hypothetical`, `forecasts`, `backtest_results`, `source_mismatches` | What the engine and dashboard read |

**Partitioning:** by `month(trade_date)` [Default]. The data is small, so fewer, larger files are better.

### 5.3 Time and calendar rules
- **Day T** means the Indian trading date. US data for T is the US close on the same calendar date (about 1:30-2:30 am IST on T+1). USD/INR for T is the ECB rate fixed at about 6:45 pm IST on T.
- **Asynchronous closes:** the three prices are taken at different clock times. This slightly distorts correlations. It is a known limitation and is stated in the report.
- **Union calendar:** a day exists if NSE **or** NYSE traded. A closed market carries its last price forward (zero return) and sets `is_carried_forward = true`.
- **Late data:** if a source is late, the day is marked `provisional` and is recomputed at the next run. Iceberg snapshots keep both versions, so "what we knew then" stays provable.

### 5.4 Portfolio [Decided rules, Default numbers]
- **Fund:** ₹100 crore paper fund, base currency INR.
- **Holdings:** a Nifty 50 ETF, an S&P 500 ETF, about 4 NSE and 4 US single stocks, the India G-Sec index position and a synthetic US 10-year Treasury.
- **Survivorship rule:** single stocks are picked using only information available in Dec 2006. Example rule: the largest stocks in the index from a dated 2006 source [Chosen in Phase 3: ADR 0014]. If a company is delisted or merged, the position is sold at its last price and the money moves to the index ETF. The remaining bias is stated openly.
- **Target weights** [Final, ADR 0014]: Nifty ETF 30%, NSE stocks 20%, India G-Sec 15%, S&P ETF 15%, US stocks 10%, US Treasury 10%.
- **Rebalance:** monthly, on the first trading day. Every position snapshot is stored with its date, so the backtest always uses the holdings of that day.
- **US Treasury pricing:** full revaluation of a constant-maturity 10-year bond from that day's yield, with duration and convexity for the shock sliders.
- **Realised loss:** *hypothetical P&L* means yesterday's positions are revalued at today's prices. This is the Basel convention for backtesting.

---

## 6. Risk engine design

**One interface:** `forecast(as_of, positions, history) -> {var_99, es_975, var_975, details}` (code: `canary.risk.methods.METHODS`; conventions: ADR 0015). Every method plugs into it, and the backtest code never knows which method it is running.

| # | Method | Idea in one line |
|---|---|---|
| M1 | Historical Simulation (250 and 500 days) | Replay the real past days on today's portfolio |
| M2 | Normal variance-covariance | Assume a bell curve and use the correlation matrix |
| M3 | EWMA (λ = 0.94, RiskMetrics) | Like M2, but recent days count more |
| M4 | Student-t | Like M3, but allows fatter tails |
| M5 | Filtered Historical Simulation | Real past shocks, rescaled to today's volatility |
| M6 | Monte Carlo (Cholesky, t-distributed) | Simulate many correlated futures. This is also the Q3 workload |

Plus **component VaR**, which shows how much each holding contributes to total risk. Random methods use fixed seeds, and the convergence of M6 is charted.

### Backtests (Phase 6, frozen in [questions.md](results/questions.md))
| Test | What it checks |
|---|---|
| Basel traffic light (250 days) | Green 0-4 breaches, yellow 5-9, red 10+ |
| Kupiec POF | Is the breach count about right? |
| Christoffersen independence and conditional coverage | Do breaches cluster together? |
| Acerbi-Szekely ES test (Z2) [Decided] | Is the average loss beyond VaR about right? |
| FZ0 joint VaR/ES score + Diebold-Mariano test [Decided] | Which method is better overall, and is the gap real? |

**Honesty note:** at 99%, one year gives only about 2.5 expected breaches, so short windows prove little. The report states the uncertainty and corrects for running many tests.

### Q2 volatility study
GARCH(1,1) is the baseline. LightGBM uses point-in-time features: past realised volatilities, VIX and India VIX, all lagged so that no future data leaks in. Each forecast feeds into M5, and the ML version is kept only if the backtests improve.

### Q3 Spark benchmark
The same M6 simulation runs in NumPy, DuckDB and PySpark (local Docker) at increasing scenario counts (10k to 10M) and synthetic portfolio sizes. We measure wall time and peak RAM, then find and fix one real Spark bottleneck (for example shuffle, skew or a missing broadcast). [Sizes decided in Phase 4: 10k-10M scenarios × 11/100/1,000 assets]

---

## 7. Daily live run

```
07:00 IST Tue-Sat · laptop Task Scheduler today, GitHub Actions once the catalog is on R2 (ADR 0017)
 1. Fetch day T from all main + check sources (+ Treasury's same-day 10-year yield) → bronze
 2. Build silver (GX checks) → mismatch table
 3. Build live gold: positions, hypothetical P&L for T (locked days are inputs only)
 4. Score every sealed forecast whose outcome is now known → docs/results/live/scores.csv
 5. Forecast the next trading day with all methods
 6. Write docs/results/live/forecasts/T.json (never rewritten) + docs/results/live/latest.json
 7. Commit as AlanChrist-A and push (this keeps the schedule alive)
 8. On a breach / failed check / mismatch / late source → open a GitHub issue (email follows)
```

- **Commit author:** set to `AlanChrist-A <alanchrist@student.tce.edu>`, so the contributor list shows only you. [Decided]
- **60-day rule:** GitHub turns off schedules in public repos after 60 days with no activity [Verified]. The daily commit should prevent this, but GitHub does not say for certain that a bot-pushed commit counts, so each run also checks that the previous trading day has a sealed forecast and opens an issue if not (ADR 0017). While the laptop runs it, the commits are your own pushes.
- **Secrets:** Tiingo key and R2 keys live in GitHub Actions secrets, never in code.
- **Retries:** a step that fails retries 3 times with backoff. If it still fails, it opens an issue and does **not** write a forecast. A missing forecast is honest; a wrong one is not.

---

## 8. Dashboard (static page)

**One page, in this order:** latest forecast, the scroll story, the game (draw your own limit), the record (every scored day against its limit), method contest (Q1), Crisis Replay, stress sliders, ML vs GARCH (Q2), Spark benchmark (Q3), known limits.

**Stress sliders [Decided]:** Nifty move, S&P move, USD/INR move, US yield move in basis points, India G-Sec move → instant P&L in ₹ on today's positions. These use only position values and sensitivities, so no raw price history is published.

**Data:** `canary site` writes `site/results/` from stored results. The latest forecast and live scores come from the public repo at each visit (ADR 0022).

---

## 9. Repository structure [Default]

```
Canary/
├─ README.md                 architecture diagram, how to run, results
├─ LICENSE                   MIT, AlanChrist-A
├─ pyproject.toml / uv.lock  Python 3.12 packages
├─ config/
│  ├─ settings.toml          all CHANGE ME values in one place
│  ├─ portfolio.toml         holdings rule, weights, fund size
│  └─ locked.toml            locked window dates
├─ src/canary/
│  ├─ cli.py                 `canary` commands
│  ├─ sources/               one file per data source
│  ├─ lake/                  Iceberg catalog, bronze/silver/gold writers
│  ├─ quality/               Great Expectations suites
│  ├─ portfolio/             holdings, rebalance, bond pricer, P&L
│  ├─ risk/                  methods M1-M6, component VaR
│  ├─ backtest/              walk-forward, tests, scoring, lock guard
│  ├─ vol/                   GARCH and LightGBM study
│  ├─ stress/                Crisis Replay and shock sliders maths
│  ├─ daily.py               the daily run
│  └─ alerts.py              GitHub issue creation
├─ bench/                    Q3 benchmark (NumPy, DuckDB, Spark)
├─ airflow/dags/             backfill, rebuild, weekly backtest, retrain
├─ docker/                   compose.yaml for Airflow + Spark
├─ site/                     the public web page
├─ results/                  public computed results + sealed forecasts
├─ tests/
├─ .github/workflows/        ci.yml, daily.yml
└─ docs/                     these docs, adr/, results/, STUDY_GUIDE.md
```

---

## 10. Open items (decided at the right phase)
| Item | When |
|---|---|
| Exact single stocks and the dated 2006 source | Done: ADR 0014 |
| Final weights | Done: ADR 0014 |
| Pass rules, windows and benchmark sizes | Done: [questions.md](results/questions.md) |
| How to fetch the G-Sec index daily: approved scripted download, or an ETF proxy with a weekly manual refresh | Phase 0 |
| Extras order | After Phase 14 |

## 11. Main risks
1. **Free data breaks or changes terms.** Each source is wrapped behind one small file and a check source exists. Phase 0 tests every source.
2. **The RAM limit (3.1 GB free).** Daily work runs in the cloud, and Airflow and Spark never run together.
3. **Basin Catalog is a young service (GA Oct 2026).** If it changes or costs money, PyIceberg can switch to a SQL catalog with only a config change.
4. **Statistics are new to you.** Each phase teaches only what it needs, and every test is written by us so you can explain it.
5. **Few breaches means weak proof.** This is stated openly, and the live track record keeps growing after the project ends.
