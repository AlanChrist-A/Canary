"""Q3 benchmark: the engines agree, and the frozen rules (skip, correctness, answer) work."""  # what is tested

from types import SimpleNamespace  # stand-ins for psutil results

import numpy as np  # arrays

from canary import bench  # the module under test


def test_synthetic_fund_is_valid():  # covariance usable by Cholesky, money adds up
    cov, v = bench.synthetic(50, 6.0)  # 50 made-up assets
    np.linalg.cholesky(cov)  # raises if not positive definite
    assert np.isclose(v.sum(), bench.FUND)  # INR 100 crore in total


def test_duckdb_matches_numpy():  # the pure-SQL engine simulates the same model
    cov, v = bench.synthetic(5, 6.0)  # small fund
    chol = np.linalg.cholesky(cov)  # L
    var_np, es_np = bench.numpy_once(chol, v, 6.0, 200_000)  # NumPy reference
    var_db, es_db = bench.duckdb_con(chol, v).execute(bench.duckdb_sql(5, 200_000, 6.0)).fetchone()  # SQL engine
    assert abs(var_db / var_np - 1) < 0.05  # same VaR within sampling noise
    assert abs(es_db / es_np - 1) < 0.05  # same ES within sampling noise


def test_queue_resumes_and_skips_after_a_failure():  # measured cells are not repeated; bigger ones skip after a failure
    done = [{"engine": "numpy", "k": 3, "n": 10, "status": "ok", "tuned": False},  # finished
            {"engine": "numpy", "k": 3, "n": 100, "status": "did not finish (RAM)", "tuned": False}]  # failed
    left = bench.queue(done, ("numpy", "duckdb"), (3,), (10, 100, 1000))  # tiny grid
    assert left == [("duckdb", 3, n, False) for n in (10, 100, 1000)]  # nothing left for NumPy
    assert {r["n"] for r in bench.skipped(done)} == {n for n in bench.SCENARIOS if n > 100}  # reported as skipped


def test_cells_wait_for_room(monkeypatch):  # battery, low RAM or a busy CPU all make a cell wait
    mem, cpu, plug = [8 * 2**30], [10.0], [True]  # a quiet, plugged-in laptop
    monkeypatch.setattr(bench.psutil, "sensors_battery", lambda: SimpleNamespace(power_plugged=plug[0]))  # charger
    monkeypatch.setattr(bench.psutil, "virtual_memory", lambda: SimpleNamespace(available=mem[0]))  # free RAM
    monkeypatch.setattr(bench.psutil, "cpu_percent", lambda interval: cpu[0])  # load
    assert bench.room(2 * 2**30) is None  # room: go
    cpu[0] = 90.0  # other projects are working
    assert "busy" in bench.room(2 * 2**30)  # wait
    mem[0] = 2 * 2**30  # RAM is short
    assert "GB free" in bench.room(2 * 2**30)  # wait
    plug[0] = False  # unplugged
    assert bench.room(0) == "on battery"  # wait


def test_answer_and_check():  # crossover and the 2% rule
    rows = [{"engine": e, "k": 3, "n": n, "median_s": t, "var99": 100.0 + d}  # fake timings
            for e, n, t, d in [("numpy", 1, 1, 0), ("duckdb", 1, 2, 0), ("spark", 1, 5, 0),
                               ("numpy", 2_000_000, 9, 0), ("duckdb", 2_000_000, None, 0), ("spark", 2_000_000, 8, 3)]]
    assert bench.answer(rows, 3) == 2_000_000  # Spark first wins there (DuckDB did not finish)
    bench.check(rows)  # adds the gap and the flag
    assert rows[0]["correct"] is None  # below 1M: not checked
    assert rows[-1]["correct"] is False  # 3% off NumPy: fails the rule
    assert bench.answer([r for r in rows if r["n"] == 1], 3) is None  # Spark never wins
    assert bench.answer(rows[:1] + rows[2:3], 3) is None  # DuckDB not measured yet: no claim
