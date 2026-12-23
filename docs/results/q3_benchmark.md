# Q3 result: at what scale does Spark beat NumPy or DuckDB on this laptop?

Rules: `docs/results/questions.md` section 3. Choices: `docs/adr/0020-q3-benchmark.md`.

## Hardware

| Item | Value |
|---|---|
| cpu | Intel(R) Core(TM) i5-10210U CPU @ 1.60GHz |
| cores | 4 physical / 8 logical |
| ram_gb | 15.8 |
| os | Windows-11-10.0.26300-SP0 |
| python | 3.12.10 |
| numpy | 2.5.5 |
| duckdb | 2.0.1 |
| spark | 4.1.4 (Docker, local[*]) |
| docker_vm | 8 CPUs, 7.8 GB |
| ram_cap | 3 GB per engine |
| date | 2026-12-23 |

## Answer

| Assets | Smallest scenario count where Spark beats both |
|---|---|
| 12 | never on this hardware |
| 100 | 1,000,000 |
| 1000 | 1,000,000 |

![crossover](q3_crossover.png)

## Every cell

| Engine | Assets | Scenarios | Status | Median s | Fastest-slowest s | Peak MB | VaR 99 (INR) | Gap to NumPy | Within 2% | Other CPU load before / after |
|---|---|---|---|---|---|---|---|---|---|---|
| numpy | 12 | 10,000 | ok | 0.01 | 0.01-0.01 | 144 | 61,932,180 | 0.00% | - | 22% / 26% |
| numpy | 12 | 100,000 | ok | 0.09 | 0.08-0.09 | 175 | 59,728,332 | 0.00% | - | 11% / 8% |
| numpy | 12 | 1,000,000 | ok | 0.87 | 0.86-0.87 | 455 | 59,711,373 | 0.00% | yes | 5% / 5% |
| numpy | 12 | 10,000,000 | ok | 8.77 | 8.74-9.04 | 2993 | 59,738,227 | 0.00% | yes | 17% / 8% |
| numpy | 100 | 10,000 | ok | 0.06 | 0.06-0.06 | 169 | 24,316,558 | 0.00% | - | 4% / 3% |
| numpy | 100 | 100,000 | ok | 0.81 | 0.79-0.82 | 446 | 24,958,536 | 0.00% | - | 9% / 4% |
| numpy | 100 | 1,000,000 | ok | 8.34 | 8.24-8.44 | 2648 | 25,055,817 | 0.00% | yes | 6% / 5% |
| numpy | 100 | 10,000,000 | did not finish (RAM) | - | - | 3080 | - | - | - | 4% / 10% |
| numpy | 1000 | 10,000 | ok | 1.08 | 1.06-1.09 | 402 | 24,785,659 | 0.00% | - | 9% / 7% |
| numpy | 1000 | 100,000 | ok | 12.54 | 12.33-12.58 | 2552 | 25,053,069 | 0.00% | - | 5% / 7% |
| numpy | 1000 | 1,000,000 | did not finish (RAM) | - | - | 3088 | - | - | - | 5% / 10% |
| numpy | 1000 | 10,000,000 | skipped (did not finish (RAM) at 1,000,000) | - | - | - | - | - | - | - |
| duckdb | 12 | 10,000 | ok | 0.12 | 0.12-0.13 | 140 | 59,307,249 | -4.24% | - | 18% / 17% |
| duckdb | 12 | 100,000 | ok | 1.14 | 1.13-1.16 | 304 | 59,551,849 | -0.30% | - | 10% / 8% |
| duckdb | 12 | 1,000,000 | ok | 13.26 | 13.05-13.32 | 2037 | 59,843,000 | 0.22% | yes | 5% / 7% |
| duckdb | 12 | 10,000,000 | did not finish (RAM) | - | - | 2587 | - | - | - | 6% / 4% |
| duckdb | 100 | 10,000 | ok | 4.64 | 4.58-5.13 | 236 | 24,985,386 | 2.75% | - | 4% / 4% |
| duckdb | 100 | 100,000 | did not finish (RAM) | - | - | 2598 | - | - | - | 6% / 14% |
| duckdb | 100 | 1,000,000 | skipped (did not finish (RAM) at 100,000) | - | - | - | - | - | - | - |
| duckdb | 100 | 10,000,000 | skipped (did not finish (RAM) at 100,000) | - | - | - | - | - | - | - |
| duckdb | 1000 | 10,000 | did not finish (RAM) | - | - | 2616 | - | - | - | 28% / 34% |
| duckdb | 1000 | 100,000 | skipped (did not finish (RAM) at 10,000) | - | - | - | - | - | - | - |
| duckdb | 1000 | 1,000,000 | skipped (did not finish (RAM) at 10,000) | - | - | - | - | - | - | - |
| duckdb | 1000 | 10,000,000 | skipped (did not finish (RAM) at 10,000) | - | - | - | - | - | - | - |
| spark | 12 | 10,000 | ok | 2.23 | 2.11-2.72 | 1430 | 57,703,938 | -6.83% | - | 7% / 45% |
| spark | 12 | 100,000 | ok | 2.59 | 2.53-3.30 | 1778 | 59,936,986 | 0.35% | - | 24% / 19% |
| spark | 12 | 1,000,000 | ok | 3.11 | 2.86-4.15 | 1586 | 59,690,515 | -0.03% | yes | 7% / 16% |
| spark | 12 | 10,000,000 | ok | 9.48 | 8.89-11.38 | 1904 | 59,636,097 | -0.17% | yes | 4% / 15% |
| spark | 100 | 10,000 | ok | 2.40 | 2.02-2.72 | 1287 | 25,417,177 | 4.53% | - | 5% / 16% |
| spark | 100 | 100,000 | ok | 2.70 | 2.45-3.50 | 1452 | 24,998,906 | 0.16% | - | 5% / 40% |
| spark | 100 | 1,000,000 | ok | 5.19 | 4.80-6.08 | 1770 | 25,112,324 | 0.23% | yes | 4% / 16% |
| spark | 100 | 10,000,000 | ok | 31.10 | 30.51-31.75 | 1994 | 25,037,584 | -0.07% | yes | 10% / 20% |
| spark | 1000 | 10,000 | ok | 3.50 | 3.20-4.73 | 2116 | 24,096,915 | -2.78% | - | 30% / 60% |
| spark | 1000 | 100,000 | ok | 12.74 | 12.20-13.20 | 3061 | 24,782,943 | -1.08% | - | 4% / 21% |
| spark | 1000 | 1,000,000 | ok | 105.76 | 104.11-124.41 | 3072 | 25,006,972 | -0.18% | yes | 5% / 30% |
| spark | 1000 | 10,000,000 | ok | 1,390.25 | 1297.46-1760.62 | 3072 | 24,976,719 | -0.30% | yes | 65% / 94% |

## How to read this

- **For the real fund (12 assets), Spark never won.** NumPy was faster at every size. The closest was 10 million scenarios: 8.77 s against 9.48 s.
- **At 100 assets Spark won on speed.** At 1 million scenarios it took 5.19 s against NumPy's 8.34 s. DuckDB had already run out of memory.
- **At 1,000 assets Spark won because the others ran out of memory.** At 100,000 scenarios, the last size NumPy finished, the two were level (12.54 s and 12.74 s).
- **NumPy was not run in batches.** It uses the risk engine's own code, which builds the whole table at once. A version that works in smaller batches could avoid the 3 GB limit; it was not tested, so this does not show that Spark beats it.
- **Start-up time is not counted** for any engine, which favours Spark.
- **The last Spark cell (1,000 assets, 10 million) is noisy.** Other programs were using 65% of the CPU just before it and 94% just after, so read its time as rough. It does not affect the answer, because Spark already won at 1 million.

## Spark bottleneck: before and after

Cell: Spark, 100 assets, 1,000,000 scenarios, median of 5 runs.

| Version | Median s | Runs (s) | Peak MB | VaR 99 | ES 97.5 |
|---|---|---|---|---|---|
| before | 5.19 | 6.1, 4.9, 5.4, 4.8, 5.2 | 1770 | 25,112,324 | 25,730,193 |
| after (cache) | 3.52 | 4.9, 4.2, 3.5, 3.2, 3.1 | 1748 | 25,112,324 | 25,730,193 |

**What the Spark UI showed (before):** every run is two jobs, `approxQuantile` for the two cut-offs and `filter + avg` for ES. Both jobs scan all 1,000,000 scenario ids again (stage input = 1,000,000 records each, about 40 s of executor time each), because a Spark DataFrame is only a recipe: the second action re-draws and revalues every scenario from scratch. **Fix:** `cache()` the loss column after it is first computed, so the ES pass reads memory instead of re-running NumPy in 8 Python workers. Same seed, so VaR and ES are identical before and after.
