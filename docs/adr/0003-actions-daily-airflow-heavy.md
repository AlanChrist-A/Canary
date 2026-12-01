# ADR 0003: GitHub Actions for the daily run, Airflow in Docker for heavy jobs

**Date:** 2026-12-01 · **Status:** Accepted

**Context:** The laptop is not always on and has about 3.1 GB of free RAM. Airflow does not run natively on Windows, and its docs recommend at least 4 GB of RAM.

**Decision:** A GitHub Actions cron job (07:00 IST, Tue-Sat) does the light daily update. Airflow 3.1 runs in Docker, started by the user when RAM is free, for backfills, rebuilds, weekly backtests and retraining.

**Why:** Daily forecasts never depend on the laptop. Airflow adds a resume skill that Hammer Time (Dagster) does not show.

**Trade-off:** There are two schedulers. Both call the same `canary` CLI commands, so the logic exists only once.
