# ADR 0020: How the Q3 Spark benchmark is run (Phase 10)

**Status:** accepted, 2026-12-10, before the grid was run. The frozen rules are in `docs/results/questions.md` section 3.

## Choices

| Item | Choice | Why |
|---|---|---|
| Engine style | Each engine runs the whole workload its own way. NumPy uses `risk.methods.simulate`, the M6 code itself. DuckDB runs one pure SQL query: Box-Muller normals from `random()`, the Cholesky matrix as a joined table, then `quantile_cont`. Spark uses `spark.range` + `mapInArrow`, with NumPy drawing each batch inside the workers | Measures the engines, not one shared kernel |
| Same algorithm | Every engine builds every asset's return (n x k), then revalues and adds up. Nobody uses the shortcut `(L'v) . z`, which would make asset count almost free | The risk engine needs per-asset losses for component VaR |
| DuckDB chi-square | One normal g per scenario, turned into chi-square through a joined table of 1,200 exact quantiles, straight line between them (amended 2026-12-22, see below) | SQL has no gamma sampler |
| RAM | Same 3 GB cap for every engine. NumPy and DuckDB run in a child process that is killed above 3 GB of process-tree RSS (polled 20 times a second). DuckDB also gets `memory_limit=2500MB` so it spills before that. Spark runs in a `--memory 3g` container inside the 3 GB Docker VM; its peak is the container's cgroup `memory.peak` | Fair budget, and the laptop cannot freeze |
| Cut-off | One child process per cell: warm-up, then 5 timed runs. If the warm-up passes 30 minutes or the RAM cap, the cell is "did not finish" and larger scenario counts at that engine and size are marked "skipped" without running | The frozen 30-minute rule, kept to a few hours in total |
| Timing | Wall time of the workload only, measured inside the engine's process. Python, JVM and Spark-session start-up are not counted (the warm-up absorbs them) | Same rule for every engine |
| Real fund | 2024-12-30 (last development forecast day): EWMA covariance, holdings and t degrees of freedom (nu = 8.35) exactly as M6 uses them. **The fund has 12 holdings, not the 11 written in questions.md**: the US Treasury position was counted with the bonds | Factual correction, not a setting change; no result had been seen |
| Synthetic funds | 100 and 1,000 assets, one-factor: beta ~ U(0.5, 1.5), 1% market vol, own vol ~ U(1%, 2.5%), equal INR in each, same nu, seed 42 | Reproducible and positive definite |
| Spark image | `docker/spark.Dockerfile`: `apache/spark:4.1.4-python3` + numpy 2.2.6, pyarrow 21.0.0, pandas 2.3.3 (mapInArrow needs all three) | Rebuildable by anyone |
| Run order | Spark cells first, then Docker is shut down (`wsl --shutdown`) to free its VM, then NumPy and DuckDB | Only about 1.2 GB was free with Docker up |
| Bottleneck | Found in the Spark UI REST API on 100 assets x 1M scenarios, fixed, and re-measured on the same cell with 5 timed runs each | Frozen rule |

## Amendment, 2026-12-22: a queue that waits for room (before the grid)
Seen before this change: a few smoke-test cells and one before/after pair for the Spark fix, none of them kept. The 2026-12-10 grid run was stopped with no output. The laptop is shared with other projects whose containers must keep running, so "Run order" above is replaced. The frozen grid, repeats, median, RAM cap and cut-off do not change.

| Item | Choice | Why |
|---|---|---|
| Docker | Never shut down. Only our own `canary-bench` container is started or removed | Other projects are using it |
| When a cell starts | Only when plugged in, with the cell's RAM plus 0.5 GB free, and other programs using at most 40% of the CPU | Does not slow the others, and a time measured at 100% load means nothing |
| Order | Smallest scenario count first; for each size the three engines run back to back when RAM allows | All three see similar conditions |
| Resume | Every finished cell is saved at once (`.local/bench/rows.json`); a rerun continues | The laptop sleeps and restarts |
| Not a result | A cell is measured again if the laptop slept or was unplugged during it, or if it crashed (3 tries) | "Did not finish" must mean the engine hit a frozen limit, not that the laptop was busy |
| Shown in the report | Fastest and slowest run, and other programs' CPU load just before and after each cell | The reader can judge how quiet it was |
| DuckDB spill | At most 10 GB on disk | Only about 20 GB is free |
| Docker VM | Now 8 GB (raised for another project on 2026-12-16). Spark's container is still capped at 3 GB | Same budget as before |

**Amendment 2026-12-22, DuckDB chi-square.** The first version used the Wilson-Hilferty formula. For a rare very negative g it gives a chi-square near 0, and that one scenario becomes a huge loss: in 40 runs of 200,000 scenarios (df 6) the ES was up to 56 times NumPy's, and VaR was 1.6% high on average. A failing CI run led to the check. The quantile table replaced it before any DuckDB cell of the kept grid was measured, so no result changed.

**Note 2026-12-23, DuckDB at 1,000 assets.** At 10,000 scenarios the SQL query joins about 5 billion rows. It filled its 2,500 MB of RAM and then the 10 GB of disk allowed above, and stopped. The limits were set before any cell was measured, so they stay, and the cell counts as "did not finish (RAM)". The code first reported this as an unknown failure and retried; it now records it. DuckDB's input table is also loaded in one step instead of row by row, which is setup and not part of any timing.
