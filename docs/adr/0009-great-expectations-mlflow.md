# ADR 0009: Great Expectations for data quality, MLflow for experiments

**Date:** 2026-12-01 · **Status:** Accepted

**Decision:** GX Core suites check silver and gold, and any failure stops the pipeline. MLflow (local) records every backtest and model run.

**Why:** Great Expectations is new compared with Hammer Time's Pandera and is often named in postings. MLflow makes every result reproducible.

**Alerts:** A GitHub issue plus email on a breach, failed run, mismatch or late source.
