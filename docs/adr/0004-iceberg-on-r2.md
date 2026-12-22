# ADR 0004: Apache Iceberg on Cloudflare R2 with Basin Catalog (formerly R2 Data Catalog)

**Date:** 2026-12-01 · **Status:** Accepted

**Context:** GitHub Actions machines are wiped after every run, but both the daily job and the laptop need the same tables. A fair backtest has to prove what data was known on each date.

**Decision:** Bronze, silver and gold are Iceberg tables in a private R2 bucket. They are managed by Basin Catalog (formerly R2 Data Catalog), which is an Iceberg REST catalog, and read through PyIceberg, DuckDB and Spark.

**Why:** Snapshots and time travel give as-of proof. R2 has a free tier and no egress fees. Iceberg is named in Goldman and JPMorgan postings.

**Status check 2026-12-01:** Basin Catalog has been generally available since 1 Oct 2026. The free monthly allowance is 1 million catalog operations, and R2 storage is free up to 10 GB. It needs an R2 subscription and a linked payment card. Our daily use is far below the free allowance [Estimate].

**Risk:** a young service whose terms may change. The fallback is a PyIceberg SQL catalog, which is a config-only change.

**Review 2026-12-22 (Phase 13):** not on R2 yet; it needs the user's Cloudflare account and card. Tables live in a local SQLite catalog, and `CANARY_STORE` picks the folder.
