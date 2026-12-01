# ADR 0004: Apache Iceberg on Cloudflare R2 with R2 Data Catalog

**Date:** 2026-12-01 · **Status:** Accepted

**Context:** GitHub Actions machines are wiped after every run, but both the daily job and the laptop need the same tables. A fair backtest has to prove what data was known on each date.

**Decision:** Bronze, silver and gold are Iceberg tables in a private R2 bucket. They are managed by R2 Data Catalog, which is an Iceberg REST catalog, and read through PyIceberg, DuckDB and Spark.

**Why:** Snapshots and time travel give as-of proof. R2 has a free tier and no egress fees. Iceberg is named in Goldman and JPMorgan postings.

**Risk:** R2 Data Catalog is in beta and billing has not started yet, with 30 days' notice before charges. The fallback is a PyIceberg SQL catalog, which is a config-only change.
