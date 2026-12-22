"""Write the public website's data files: `canary site` (ADR 0022). Computed results only, never a price."""  # what this file does

import json  # output files
import re  # read the gate column of the reports
import shutil  # copy files

import pandas as pd  # tables

from canary.catalog import get_catalog  # the Iceberg catalog
from canary.config import RESULTS_DIR, ROOT  # folders

DATA = ROOT / "site" / "results"  # what the page loads
LAKH = 1e5  # rupees are rounded to lakh (0.01 crore), the precision the page shows


def _wide(df: pd.DataFrame, column: str) -> pd.DataFrame:  # one row per day, one column per method
    return df.pivot(index="date", columns="method", values=column).sort_index()


def _gate(report: str) -> dict:  # method -> True if it passed, from the first results table of a report
    rows = re.findall(r"^\| (M\d\w?) \|.*\| \**(pass|fail)\** \|$", (RESULTS_DIR / report).read_text(encoding="utf-8"), re.MULTILINE)
    return {m: verdict == "pass" for m, verdict in rows}  # seven methods


def days(catalog) -> dict:  # every scored day: the loss and each method's VaR 99%
    dev = catalog.load_table("gold.forecasts").scan().to_pandas()  # 2013-2024
    locked = catalog.load_table("locked.forecasts").scan().to_pandas()  # the stored result of the one opening
    both = pd.concat([dev, locked[locked["study"] == "Q1"]])  # the same seven methods in both
    var, loss = _wide(both, "var_99"), _wide(both, "loss").iloc[:, 0]  # the loss is the same for every method
    if var.isna().any().any() or loss.isna().any():  # a gap would shift every later day
        raise ValueError("a scored day has no forecast")  # stop
    q2 = catalog.load_table("gold.q2_forecasts").scan().to_pandas()  # GARCH and LightGBM, 2013-2024
    q2 = q2[q2["loss"] > q2["var_99"]]  # their breaches only
    return {"dates": [str(d) for d in var.index], "loss": (loss / LAKH).round().astype(int).tolist(),
            "var": {m: (var[m] / LAKH).round().astype(int).tolist() for m in var},
            "breach": {m: [i for i, b in enumerate(loss > var[m]) if b] for m in var},  # exact, before rounding
            "dev_days": int((pd.Series(var.index.astype(str)) < "2025-01-01").sum()),  # where the locked window starts
            "gate_dev": _gate("backtest_dev.md"), "gate_locked": _gate("locked_verdict.md"),
            "ml": {m: [str(d) for d in sorted(g["date"])] for m, g in q2.groupby("method")}}


def run() -> dict:  # `canary site`
    out = days(get_catalog())  # history
    DATA.mkdir(parents=True, exist_ok=True)  # first run
    (DATA / "days.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")  # compact
    for src in ("stress.json", "live/latest.json"):  # small files the page also needs
        shutil.copy(RESULTS_DIR / src, DATA)  # latest.json is the fallback when GitHub cannot be reached
    return {m: len(b) for m, b in out["breach"].items()}  # breaches per method, for a quick look
