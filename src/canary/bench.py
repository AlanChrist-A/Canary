"""Q3 benchmark: at what scale does Spark beat NumPy or DuckDB on this laptop? (frozen in questions.md section 3)

The same M6 workload runs in three engines: draw correlated Student-t shocks, revalue every holding,
then take VaR 99% and ES 97.5%. Each cell (engine x assets x scenarios) runs in its own process:
1 warm-up, then 5 timed runs. Peak RAM is watched from outside. Choices are in docs/adr/0020-q3-benchmark.md.
"""  # what this file does

import datetime as dt  # the as-of date of the real fund
import json  # results file
import platform  # OS name
import statistics  # median
import subprocess  # child processes and Docker
import sys  # the running Python
import threading  # read a child's output while watching its memory
import time  # clocks
from pathlib import Path  # file paths

import numpy as np  # arrays
import psutil  # memory of a process tree

ROOT = Path(__file__).resolve().parents[2]  # the repo folder
WORK = ROOT / ".local" / "bench"  # inputs and scratch (never committed)
OUT_MD = ROOT / "docs" / "results" / "q3_benchmark.md"  # the report
OUT_JSON = ROOT / "docs" / "results" / "q3_benchmark.json"  # every cell's raw numbers
OUT_PNG = ROOT / "docs" / "results" / "q3_crossover.png"  # the crossover chart
IMAGE = "canary-spark:4.1.4"  # built from docker/spark.Dockerfile
AS_OF = dt.date(2024, 12, 30)  # last development forecast day (target 2024-12-31)
FUND = 100 * 10**7  # INR 100 crore
SIZES = (12, 100, 1000)  # real fund (12 holdings), then synthetic
SCENARIOS = (10_000, 100_000, 1_000_000, 10_000_000)  # frozen grid
ENGINES = ("numpy", "duckdb", "spark")  # frozen engines
RUNS = 5  # timed runs after 1 warm-up
CUTOFF = 30 * 60  # seconds allowed for the warm-up run
RAM_CAP = 3 * 1024**3  # 3 GB for every engine
SEED = 42  # same seed as the risk engine


def fund_inputs() -> tuple[np.ndarray, np.ndarray, float]:  # the real fund's covariance, values and t df
    from canary.risk import methods as m  # the risk engine (needs the catalog)
    from canary.risk import run

    returns, positions = run.load()  # gold tables
    pos = run.holdings(AS_OF, positions)  # INR held at the close
    r, v = m._window(AS_OF, pos, returns, m.WINDOW)  # last 500 days
    nu, _ = m._refit_df(AS_OF, pos, returns)  # the M4/M6 degrees of freedom
    return m.ewma_cov(r), v, nu  # exactly what M6 would use that day


def synthetic(k: int, nu: float, seed: int = SEED) -> tuple[np.ndarray, np.ndarray]:  # k-asset one-factor fund
    rng = np.random.default_rng(seed)  # fixed seed
    beta = rng.uniform(0.5, 1.5, k)  # how much each asset follows the market
    idio = rng.uniform(0.01, 0.025, k)  # each asset's own daily volatility
    cov = np.outer(beta, beta) * 0.01**2 + np.diag(idio**2)  # 1% market vol + own risk
    return cov, np.full(k, FUND / k)  # equal INR in every asset


def inputs(k: int) -> Path:  # write the npz every engine reads for k assets
    WORK.mkdir(parents=True, exist_ok=True)  # make the scratch folder
    path = WORK / f"inputs_k{k}.npz"  # one file per size
    if not path.exists():  # build once
        cov, v, nu = fund_inputs()  # the real fund
        if k != len(v):  # a synthetic size
            cov, v = synthetic(k, nu)  # same t df, made-up holdings
        np.savez(path, chol=np.linalg.cholesky(cov), v=v, nu=nu)  # L with L L' = covariance
    return path  # where it is


def var_es(loss: np.ndarray) -> tuple[float, float]:  # same rule as risk.methods._simulated
    var99, var975 = np.quantile(loss, (0.99, 0.975))  # interpolated quantiles
    return float(var99), float(loss[loss >= var975].mean())  # VaR 99, ES 97.5


def numpy_once(chol: np.ndarray, v: np.ndarray, nu: float, n: int) -> tuple[float, float]:  # NumPy engine
    from canary.risk.methods import simulate  # the M6 code itself

    r = simulate(chol @ chol.T, nu, n, SEED)  # n x k correlated t returns
    return var_es(-(r * v).sum(axis=1))  # revalue, then VaR and ES


def duckdb_sql(k: int, n: int, nu: float) -> str:  # the whole workload as one SQL query
    a = 2 / (9 * nu)  # Wilson-Hilferty constant
    return f"""
    WITH z AS (  -- one standard normal per scenario and asset (Box-Muller)
        SELECT s, j, sqrt(-2 * ln(1 - random())) * cos(2 * pi() * random()) AS z
        FROM range({n}) t(s), range({k}) a(j)),
    x AS (  -- correlate: x_i = sum_j L_ij z_j
        SELECT z.s, c.i, sum(c.l * z.z) AS x FROM z JOIN chol c ON z.j = c.j GROUP BY z.s, c.i),
    w AS (  -- chi-square(nu)/nu per scenario, Wilson-Hilferty from one normal g
        SELECT s, greatest(power(1 - {a} + g * sqrt({a}), 3), 1e-12) AS w
        FROM (SELECT s, sqrt(-2 * ln(1 - random())) * cos(2 * pi() * random()) AS g FROM range({n}) t(s))),
    loss AS MATERIALIZED (  -- revalue every holding, add up, scale to t shocks
        SELECT x.s, -sum(val.v * x.x) / sqrt(any_value(w.w)) * sqrt({(nu - 2) / nu}) AS loss
        FROM x JOIN val ON x.i = val.i JOIN w ON x.s = w.s GROUP BY x.s)
    SELECT quantile_cont(loss, 0.99),  -- VaR 99
           (SELECT avg(loss) FROM loss WHERE loss >= (SELECT quantile_cont(loss, 0.975) FROM loss))  -- ES 97.5
    FROM loss"""  # one statement


def duckdb_con(chol: np.ndarray, v: np.ndarray):  # a DuckDB connection holding the Cholesky and value tables
    import duckdb  # imported here so the parent process stays light

    con = duckdb.connect()  # in-memory database
    con.execute(f"SET memory_limit='2500MB'; SET temp_directory='{(WORK / 'duck_tmp').as_posix()}'")  # spill below 3 GB
    i, j = np.tril_indices(len(v))  # lower triangle positions
    con.execute("CREATE TABLE chol(i INT, j INT, l DOUBLE)")  # L as rows
    con.executemany("INSERT INTO chol VALUES (?, ?, ?)", list(zip(i.tolist(), j.tolist(), chol[i, j].tolist())))  # fill
    con.execute("CREATE TABLE val(i INT, v DOUBLE)")  # holding values
    con.executemany("INSERT INTO val VALUES (?, ?)", list(enumerate(v.tolist())))  # fill
    return con  # ready


def child(engine: str, path: str, n: int, runs: int) -> None:  # runs inside the child process for one cell
    d = np.load(path)  # inputs
    chol, v, nu = d["chol"], d["v"], float(d["nu"])  # unpack
    if engine == "numpy":  # vectorised arrays
        once = lambda: numpy_once(chol, v, nu, n)  # one run
    else:  # pure SQL
        con, sql = duckdb_con(chol, v), duckdb_sql(len(v), n, nu)  # tables + query
        once = lambda: con.execute(sql).fetchone()  # one run
    for label in ["WARM"] + ["RUN"] * runs:  # warm-up, then the timed runs
        t0 = time.perf_counter()  # start the clock
        var, es = once()  # the workload
        print(f"{label} {time.perf_counter() - t0}", flush=True)  # its wall time
    print(f"RESULT {var} {es}", flush=True)  # numbers from the last run


def spark_cmd(path: Path, n: int, runs: int, tuned: bool = False, hold: int = 0, ui: bool = False) -> list[str]:  # docker run
    cmd = ["docker", "run", "--rm", "--name", "canary-bench", "--memory", "3g",  # capped container
           "-v", f"{(ROOT / 'bench').as_posix()}:/bench:ro", "-v", f"{WORK.as_posix()}:/work:ro"]  # code + inputs
    cmd += ["-p", "127.0.0.1:4040:4040"] if ui else []  # Spark UI on this laptop only, not the network
    cmd += [IMAGE, "/opt/spark/bin/spark-submit", "/bench/spark_mc.py", f"/work/{path.name}", str(n), str(runs)]  # job
    return cmd + (["--tuned"] if tuned else []) + (["--hold", str(hold)] if hold else [])  # options


def cell(engine: str, k: int, n: int, runs: int = RUNS, tuned: bool = False) -> dict:  # one benchmark cell
    path = inputs(k)  # the inputs file
    cmd = (spark_cmd(path, n, runs, tuned) if engine == "spark"
           else [sys.executable, "-m", "canary.bench", engine, str(path), str(n), str(runs)])  # host child
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)  # start it
    lines: list[str] = []  # its output
    reader = threading.Thread(target=lambda: lines.extend(p.stdout), daemon=True)  # collect output
    reader.start()  # in the background
    peak, start, status = 0, time.monotonic(), "ok"  # watch state
    while p.poll() is None:  # still running
        if engine != "spark":  # host engines: sum RSS of the process tree
            try:  # the process may end between calls
                tree = [psutil.Process(p.pid)] + psutil.Process(p.pid).children(recursive=True)  # it and its children
                peak = max(peak, sum(q.memory_info().rss for q in tree))  # total resident memory
            except psutil.NoSuchProcess:  # it just ended
                break  # stop watching
            if peak > RAM_CAP:  # over budget
                status = "did not finish (RAM)"  # frozen rule
        warm = any(s.startswith("WARM") for s in lines)  # warm-up done?
        if not warm and time.monotonic() - start > CUTOFF:  # warm-up too slow
            status = "did not finish (30 min)"  # frozen rule
        if warm and time.monotonic() - start > CUTOFF * (runs + 1):  # timed runs stuck
            status = "did not finish (30 min)"  # same rule per run
        if status != "ok":  # stop the cell
            subprocess.run(["docker", "rm", "-f", "canary-bench"], capture_output=True, check=False) if engine == "spark" else p.kill()  # kill
            break  # done watching
        time.sleep(0.05)  # poll 20 times a second
    p.wait()  # reap the child
    reader.join(timeout=5)  # finish reading
    out = {s.split()[0]: s.split()[1:] for s in lines if s.split()}  # last value of each label
    times = [float(s.split()[1]) for s in lines if s.startswith("RUN")]  # timed runs
    if status == "ok" and (p.returncode != 0 or len(times) < runs):  # crashed (e.g. out of memory in Docker)
        status = "did not finish (RAM)" if p.returncode in (137, -9, 3221225477) else f"failed (exit {p.returncode})"  # why
    if engine == "spark" and "PEAK" in out:  # container measured itself
        peak = int(out["PEAK"][0])  # cgroup peak bytes
    var, es = (float(x) for x in out["RESULT"]) if status == "ok" else (None, None)  # numbers
    return {"engine": engine, "k": k, "n": n, "status": status, "median_s": statistics.median(times) if status == "ok" else None,
            "times_s": times, "peak_mb": round(peak / 2**20) if peak > 0 else None, "var99": var, "es975": es, "tuned": tuned}


def grid(engines=ENGINES, sizes=SIZES, scenarios=SCENARIOS, log=print) -> list[dict]:  # every cell, smallest first
    rows = []  # results
    for engine in engines:  # each engine
        for k in sizes:  # each portfolio size
            failed = None  # first failure at this size
            for n in scenarios:  # growing scenario counts
                if failed:  # a smaller cell already failed
                    r = {"engine": engine, "k": k, "n": n, "status": f"skipped ({failed} at smaller n)"}  # frozen skip rule
                else:  # run it
                    r = cell(engine, k, n)  # one cell
                    failed = None if r["status"] == "ok" else r["status"]  # remember a failure
                rows.append(r)  # keep it
                log(r)  # show progress
    return rows  # all cells


def check(rows: list[dict]) -> None:  # frozen correctness rule: VaR within 2% of NumPy at 1M+
    ref = {(r["k"], r["n"]): r["var99"] for r in rows if r["engine"] == "numpy" and r.get("var99")}  # NumPy VaRs
    for r in rows:  # every finished cell
        if not r.get("var99"):  # nothing to check
            continue  # next
        base = ref.get((r["k"], r["n"])) or ref.get((r["k"], max((n for k, n in ref if k == r["k"]), default=0)))  # same or largest
        r["var_gap"] = None if not base else r["var99"] / base - 1  # relative gap to NumPy
        r["correct"] = None if r["n"] < 1_000_000 or base is None else abs(r["var_gap"]) <= 0.02  # rule from 1M up


def answer(rows: list[dict], k: int) -> int | None:  # smallest n where Spark's median beats both others
    t = {(r["engine"], r["n"]): r.get("median_s") for r in rows if r["k"] == k and not r.get("tuned")}  # timings
    for n in sorted({r["n"] for r in rows if r["k"] == k}):  # growing n
        s = t.get(("spark", n))  # Spark's time
        others = [t.get((e, n)) for e in ("numpy", "duckdb")]  # the others (None = did not finish)
        if s is not None and all(o is None or s < o for o in others):  # Spark finished and is fastest
            return n  # the crossover
    return None  # never on this hardware


def hardware() -> dict:  # recorded next to the results (frozen rule)
    import duckdb  # version only

    cpu = subprocess.run(["powershell", "-NoProfile", "-c", "(Get-CimInstance Win32_Processor).Name"],
                         capture_output=True, text=True, check=False).stdout.strip() or platform.processor()  # CPU name
    vm = subprocess.run(["docker", "info", "--format", "{{.NCPU}} {{.MemTotal}}"], capture_output=True, text=True, check=False).stdout.split()  # VM
    return {"cpu": cpu, "cores": f"{psutil.cpu_count(logical=False)} physical / {psutil.cpu_count()} logical",
            "ram_gb": round(psutil.virtual_memory().total / 2**30, 1), "os": platform.platform(),
            "python": platform.python_version(), "numpy": np.__version__, "duckdb": duckdb.__version__,
            "spark": "4.1.4 (Docker, local[*])", "docker_vm": f"{vm[0]} CPUs, {int(vm[1]) / 2**30:.1f} GB" if len(vm) == 2 else "?",
            "ram_cap": "3 GB per engine", "date": dt.date.today().isoformat()}


def chart(rows: list[dict], path: Path = OUT_PNG) -> None:  # median time vs scenarios, one panel per size
    import matplotlib  # plotting

    matplotlib.use("Agg")  # no window
    import matplotlib.pyplot as plt  # the plotting API

    fig, axes = plt.subplots(1, len(SIZES), figsize=(13, 4), sharey=True)  # one panel per size
    for ax, k in zip(axes, SIZES):  # each size
        for e in ENGINES:  # each engine
            pts = [(r["n"], r["median_s"]) for r in rows if r["engine"] == e and r["k"] == k and r.get("median_s") and not r.get("tuned")]
            if pts:  # something finished
                ax.plot(*zip(*pts), marker="o", label=e)  # its curve
        ax.set(xscale="log", yscale="log", xlabel="scenarios", title=f"{k} assets")  # log-log
        ax.grid(alpha=0.3)  # light grid
    axes[0].set_ylabel("median wall time (s)")  # y label
    axes[0].legend()  # engine names
    fig.suptitle("Q3: M6 Monte Carlo, median of 5 runs (missing point = did not finish)")  # title
    fig.tight_layout()  # no overlaps
    fig.savefig(path, dpi=120)  # write it
    plt.close(fig)  # free memory


def _fmt(x, p=2) -> str:  # number or a dash
    return "-" if x is None else f"{x:,.{p}f}"  # formatted


def write_md(rows: list[dict], hw: dict, tuning: dict | None, path: Path = OUT_MD) -> None:  # the report
    L = ["# Q3 result: at what scale does Spark beat NumPy or DuckDB on this laptop?", "",
         "Rules: `docs/results/questions.md` section 3. Choices: `docs/adr/0020-q3-benchmark.md`.", "",
         "## Hardware", "", "| Item | Value |", "|---|---|"] + [f"| {a} | {b} |" for a, b in hw.items()]
    L += ["", "## Answer", "", "| Assets | Smallest scenario count where Spark beats both |", "|---|---|"]
    L += [f"| {k} | {f'{answer(rows, k):,}' if answer(rows, k) else 'never on this hardware'} |" for k in SIZES]
    L += ["", "![crossover](q3_crossover.png)", "", "## Every cell", "",
          "| Engine | Assets | Scenarios | Status | Median s | Peak MB | VaR 99 (INR) | Gap to NumPy | Within 2% |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:  # one line per cell
        if r.get("tuned"):  # tuning rows go in their own section
            continue  # skip
        ok = {True: "yes", False: "**no**", None: "-"}[r.get("correct")]  # correctness flag
        gap = None if r.get("var_gap") is None else 100 * r["var_gap"]  # percent
        L.append(f"| {r['engine']} | {r['k']} | {r['n']:,} | {r['status']} | {_fmt(r.get('median_s'))} | "
                 f"{r.get('peak_mb') or '-'} | {_fmt(r.get('var99'), 0)} | {_fmt(gap)}% | {ok} |")  # the row
    if tuning:  # before/after section
        L += ["", "## Spark bottleneck: before and after", ""] + tuning["text"]  # written by hand from the Spark UI
    path.write_text("\n".join(L) + "\n", encoding="utf-8")  # save


def run_part(part: str) -> list[dict]:  # "spark" or "host": Docker is stopped between the two to free RAM
    engines = ("spark",) if part == "spark" else ("numpy", "duckdb")  # which engines this part runs
    for k in SIZES:  # build every inputs file before Docker or the catalog is needed
        inputs(k)  # cached npz
    if part == "spark":  # Docker is up now, so its VM size can be read
        (WORK / "hardware.json").write_text(json.dumps(hardware(), indent=1), encoding="utf-8")  # frozen rule
    if part == "spark":  # the bottleneck before/after, in the same quiet run
        tuning = [cell("spark", 100, 1_000_000, tuned=t) for t in (False, True)]  # cell chosen in the Spark UI
        (WORK / "tuning.json").write_text(json.dumps(tuning, indent=1), encoding="utf-8")  # keep them
    rows = grid(engines)  # the cells
    (WORK / f"rows_{part}.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")  # keep them
    return rows  # results


def report() -> str:  # merge both parts, check, chart, write the report
    rows = [r for p in ("host", "spark") for r in json.loads((WORK / f"rows_{p}.json").read_text(encoding="utf-8"))]  # all cells
    check(rows)  # frozen 2% rule
    tuning = json.loads((WORK / "tuning.json").read_text(encoding="utf-8"))  # before/after cells
    hw = json.loads((WORK / "hardware.json").read_text(encoding="utf-8"))  # recorded while Docker was up
    OUT_JSON.write_text(json.dumps({"hardware": hw, "cells": rows, "tuning": tuning}, indent=1), encoding="utf-8")  # raw numbers
    chart(rows)  # the crossover chart
    b, a = tuning  # before and after
    text = [f"Cell: Spark, {b['k']} assets, {b['n']:,} scenarios, median of 5 runs.", "",
            "| Version | Median s | Runs (s) | Peak MB | VaR 99 | ES 97.5 |", "|---|---|---|---|---|---|"]
    text += [f"| {'after (cache)' if r['tuned'] else 'before'} | {r['median_s']:.2f} | {', '.join(f'{t:.1f}' for t in r['times_s'])} | "
             f"{r['peak_mb']} | {r['var99']:,.0f} | {r['es975']:,.0f} |" for r in (b, a)]
    write_md(rows, hw, {"text": text + ["", TUNING_NOTE]})  # the report
    return OUT_MD.read_text(encoding="utf-8")  # show it


TUNING_NOTE = """**What the Spark UI showed (before):** every run is two jobs, `approxQuantile` for the two cut-offs and `filter + avg` for ES. Both jobs scan all 1,000,000 scenario ids again (stage input = 1,000,000 records each, about 40 s of executor time each), because a Spark DataFrame is only a recipe: the second action re-draws and revalues every scenario from scratch. **Fix:** `cache()` the loss column after it is first computed, so the ES pass reads memory instead of re-running NumPy in 8 Python workers. Same seed, so VaR and ES are identical before and after."""


if __name__ == "__main__":  # `python -m canary.bench ENGINE INPUTS N RUNS` (the child process)
    child(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))  # run one cell
