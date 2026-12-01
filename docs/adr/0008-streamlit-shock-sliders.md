# ADR 0008: Streamlit dashboard, read-only, with stress shock sliders only

**Date:** 2026-12-01 · **Status:** Accepted

**Decision:** The Streamlit Community Cloud app reads only computed files in `results/`. Visitors can move shock sliders (market, FX and yield moves) and see the instant P&L. Weight sliders are not offered.

**Why:** Weight sliders would need per-asset return history online, which is a licence grey area. Shock sliders need only today's positions and sensitivities.
