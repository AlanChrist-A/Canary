# ADR 0006: US bond priced from yields, Indian bond from the G-Sec index

**Date:** 2026-12-01 · **Status:** Accepted

**Context:** Free daily Indian government bond yields are not reliably available. The Nifty 10 yr Benchmark G-Sec index has published daily values only from 3 Jan 2011 (verified 2026-12-01; see ADR 0011).

**Decision:** The US 10-year bond is fully revalued from daily Treasury yields, with duration and convexity. The Indian bond is modelled through the G-Sec total-return index.

**Revisit if:** Phase 0 finds a dependable free daily Indian yield source. In that case, India yield-curve pricing becomes an extra.
