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

## 4. How to review the code
- Does every line have a true, simple comment?
- Does any code read data dated after the forecast date (look-ahead)?
- Does any code touch the locked window without the guard?
- Are all money values in INR, and is FX converted in one place only?
- Do the tests cover the rule this file protects?

## 5. How to change things safely
- Settings live in `config/*.toml` and are marked `CHANGE ME`.
- To add a risk method, add one file in `src/canary/risk/` that follows the shared interface. The backtest picks it up without other changes.
- To add a data source, add one file in `src/canary/sources/` with the same `fetch(day)` shape.
