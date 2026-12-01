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
*(Filled in from Phase 0 onwards.)*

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
