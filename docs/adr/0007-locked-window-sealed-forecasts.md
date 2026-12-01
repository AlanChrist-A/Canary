# ADR 0007: Locked test window and sealed daily forecasts

**Date:** 2026-12-01 · **Status:** Accepted

**Decision:** History runs from Jan 2011 to Nov 2026 (ADR 0011). Development uses walk-forward tests over 2013-2024. The window from 2025-01-01 to 2026-11-30 is locked and opened once with `canary open-locked`. From Phase 7 onwards, each day's forecast is committed to the public repo before its outcome exists.

**Why:** This stops us tuning to the test, and git timestamps prove that the live forecasts were never edited.

**Measures:** Basel-style: 99% one-day VaR, 97.5% ES, traffic light, Kupiec, Christoffersen and an ES backtest.
