"""Q3 benchmark: the engines agree, and the frozen rules (skip, correctness, answer) work."""  # what is tested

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


def test_grid_skips_after_a_failure(monkeypatch):  # frozen rule: bigger cells skip once a smaller one fails
    def fake(engine, k, n):  # fails from 100 scenarios up
        return {"engine": engine, "k": k, "n": n, "status": "ok" if n < 100 else "did not finish (RAM)"}  # result

    monkeypatch.setattr(bench, "cell", fake)  # no real runs
    rows = bench.grid(("numpy",), (3,), (10, 100, 1000), log=lambda r: None)  # tiny grid
    assert [r["status"][:7] for r in rows] == ["ok", "did not", "skipped"]  # ran, failed, skipped


def test_answer_and_check():  # crossover and the 2% rule
    rows = [{"engine": e, "k": 3, "n": n, "median_s": t, "var99": 100.0 + d}  # fake timings
            for e, n, t, d in [("numpy", 1, 1, 0), ("duckdb", 1, 2, 0), ("spark", 1, 5, 0),
                               ("numpy", 2_000_000, 9, 0), ("duckdb", 2_000_000, None, 0), ("spark", 2_000_000, 8, 3)]]
    assert bench.answer(rows, 3) == 2_000_000  # Spark first wins there (DuckDB did not finish)
    bench.check(rows)  # adds the gap and the flag
    assert rows[0]["correct"] is None  # below 1M: not checked
    assert rows[-1]["correct"] is False  # 3% off NumPy: fails the rule
    assert bench.answer([r for r in rows if r["n"] == 1], 3) is None  # Spark never wins
