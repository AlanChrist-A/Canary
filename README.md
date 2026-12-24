# Canary

**An early-warning risk engine for a paper ₹100 crore fund that holds Indian and US assets.**

Canary forecasts how much the fund could lose on its next trading day (99% VaR and 97.5% Expected Shortfall). It commits each forecast publicly before the result is known, and it tests which risk method works on years the methods never saw.

**[Open the live dashboard](https://canary.alanchrist.workers.dev)**

## Results

| Question | Answer | Evidence |
|---|---|---|
| Q1: which of 7 risk methods can be trusted? | **M4 (EWMA volatility + Student-t).** It passed every test on 2013-2024, then again on a locked window opened once: 6 breaches in 497 days, 5.0 expected | [Backtest](docs/results/backtest_dev.md), [final verdict](docs/results/locked_verdict.md) |
| Q2: does machine learning improve the volatility forecast? | **No.** LightGBM gave 156 breaches against 32 for GARCH(1,1), with 31.1 expected | [Q2 study](docs/results/q2_volatility.md) |
| Q3: when is Spark worth it? | **Not for this fund.** With its 12 holdings, NumPy won at every size up to 10 million scenarios. With 100 or 1,000 assets, Spark won from 1 million scenarios | [Benchmark](docs/results/q3_benchmark.md), [method](docs/adr/0020-q3-benchmark.md) |
| What would a past crisis do to the fund today? | 2008 replayed: worst day 7.4 times the 1-day VaR, and 25.5% of the fund lost in 10 weeks | [Crisis Replay](docs/results/crisis_replay.md) |

The questions, tests and pass rules were [written down](docs/results/questions.md) before any backtest result existed.

![Crisis Replay](docs/results/crisis_replay.png)

## How it works

```mermaid
flowchart LR
  S["Sources<br>Yahoo, ECB, FRED, Treasury"] --> B["Bronze<br>raw, append-only"]
  B --> V["Silver<br>clean, INR, checked"]
  V --> G["Gold<br>positions, daily P&L"]
  G --> R["Risk engine<br>7 methods"]
  R --> T["Backtests<br>+ locked window"]
  R --> F["Sealed daily forecast"]
  G --> C["Crisis Replay<br>+ shocks"]
  T --> D["Public web page"]
  F --> D
  C --> D
```

Bronze, silver and gold are Apache Iceberg tables. Great Expectations checks stop the pipeline on bad data, and MLflow records the model runs. More detail: [architecture](docs/ARCHITECTURE.md), [decisions](docs/adr), [study guide](docs/STUDY_GUIDE.md).

## Run it

You need [uv](https://docs.astral.sh/uv/). It installs Python 3.12 and every package.

```
git clone https://github.com/AlanChrist-A/Canary
cd Canary
uv sync
uv run pytest
uv run python -m http.server 8000 --directory site
```

The last line serves the dashboard at http://localhost:8000. It works straight away, because the computed results are in the repo. Raw prices are not, for licence reasons. To build your own tables from the free sources (no keys needed):

```
uv run canary ingest all
uv run canary silver
uv run canary gold
uv run canary backtest
```

Other commands: `canary stress` (Crisis Replay), `canary daily` (the live run), `canary bench` (Q3), and `canary --help` for the rest.

**Docker is optional.** `canary up` starts Airflow at http://localhost:8085 (allow about 10 minutes, since it installs packages first), and `canary down` stops it. For the Spark part of Q3, build the image once: `docker compose -f docker/compose.yaml build spark`.

## Learn from it

The code is commented line by line in simple words. If you are a student, start with [Starting from zero](docs/STUDY_GUIDE.md#starting-from-zero): nine steps from the easiest file to the hardest, each with a test to run. Every choice has a short note in [docs/adr](docs/adr).

## Known limitations

- **The live record is short.** It runs on a laptop until the tables move to Cloudflare R2, so a day is missed when the laptop is off or asleep until the market opens. A missed day is never filled in later.
- **99% tests are weak on short windows.** 497 locked days give about 5 expected breaches: enough to catch a bad method, not to prove a good one.
- **Yahoo is the main price source.** NSE blocks scripts, and this project does not work around that ([ADR 0013](docs/adr/0013-nse-blocked-yahoo-main-for-india.md)).
- **The Indian bond is an ETF that started in 2018.** The fund holds that weight as cash until May 2020, when the ETF has the 500 days of history the methods need.
- **Airflow in Docker keeps its own tables,** because Iceberg stores absolute paths. A shared R2 catalog will fix this.
- **Two dependencies had published security advisories without a fix on 2026-12-22:** LightGBM 4.7.0 (CVE-2026-92786) and Pillow 13.0.0 (CVE-2026-137940). A check found no path to either from Canary's code.

**Disclaimer:** this is an educational project with a paper portfolio. It is not investment advice. Raw market data is not redistributed.

Licence: MIT · Author: AlanChrist-A
