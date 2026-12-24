"""Phase 12: the public page agrees with our results, and no raw price is published."""  # what is tested

import json  # result files
import re  # file names inside the page
import shutil  # find Node
import subprocess  # git and Node
from pathlib import Path  # file paths

import pandas as pd  # small tables
import pytest  # test runner

from canary import shock, site  # code under test
from canary.config import ROOT  # the repo folder

SITE = ROOT / "site"  # the public page
ALLOWED = ("docs/results/live/", "docs/results/stress.json", "docs/results/q3_benchmark.json", "site/results/")  # public data files
FORBIDDEN = {"open", "high", "low", "close", "adj_close", "price", "price_inr", "price_prev", "usdinr", "dgs10", "units", "volume"}


def _keys(x) -> set:  # every key anywhere inside a JSON value
    if isinstance(x, dict):  # an object
        return set(x) | {k for v in x.values() for k in _keys(v)}  # its keys and the nested ones
    return {k for v in x for k in _keys(v)} if isinstance(x, list) else set()  # a list, or a plain value


def _load(name: str) -> dict:  # one of the page's data files
    return json.loads((SITE / "results" / name).read_text(encoding="utf-8"))


def test_no_raw_price_in_the_repo():  # licensed data must never be committed (ADR 0005)
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    data = [f for f in files if Path(f).suffix in {".csv", ".json", ".parquet", ".xlsx", ".db", ".npz", ".zip"}]  # data files
    assert data and all(f.startswith(ALLOWED) for f in data)  # only computed results
    for f in data:  # look inside each one
        text = (ROOT / f).read_text(encoding="utf-8")  # its content
        names = _keys(json.loads(text)) if f.endswith(".json") else set(text.splitlines()[0].split(","))  # field names
        assert not names & FORBIDDEN, f  # no price-like field


def test_page_numbers_match_the_reports():  # the page must never disagree with the committed results
    d = _load("days.json")  # every scored day
    size = len(d["dates"])  # number of days
    assert len(d["loss"]) == size and all(len(v) == size for v in d["var"].values())  # nothing is shifted
    for report, late, gate in (("backtest_dev.md", False, "gate_dev"), ("locked_verdict.md", True, "gate_locked")):  # both periods
        rows = re.findall(r"^\| (M\d\w?) \|.*?\| (\d+) \(", (ROOT / "docs/results" / report).read_text(encoding="utf-8"), re.MULTILINE)
        assert len(rows) == 7 and set(d[gate]) == set(d["var"])  # all seven methods
        for method, breaches in rows:  # the count printed in the report
            assert sum((i >= d["dev_days"]) == late for i in d["breach"][method]) == int(breaches), (report, method)
    assert _load("stress.json") == json.loads((ROOT / "docs/results/stress.json").read_text(encoding="utf-8"))  # not an old copy


def test_a_missing_forecast_stops_the_export():  # a gap would move every later day on the page
    day = {"date": ["2013-01-01", "2013-01-02"], "loss": [1e7, 2e7], "var_99": [3e7, 3e7]}  # two days
    full = pd.DataFrame({**day, "method": "M4", "study": "Q1"})  # M4 has both
    short = pd.DataFrame({**day, "method": "M6", "study": "Q1"}).head(1)  # M6 misses one

    class Fake:  # stands in for the Iceberg catalog
        def load_table(self, name):  # the locked table is empty here
            # full forecasts, or nothing for the locked table
            self.rows = pd.concat([full, short]) if name == "gold.forecasts" else full.head(0)
            return self  # lets the calls be chained

        def scan(self):  # same object again
            return self

        def to_pandas(self):  # the rows
            return self.rows

    with pytest.raises(ValueError, match="no forecast"):  # refuses
        site.days(Fake())


def test_every_file_the_page_uses_exists():  # a wrong name would break only the public site
    text = "".join((SITE / f).read_text(encoding="utf-8") for f in ("index.html", "app.js", "motion.js", "style.css"))  # the page's code
    names = set(re.findall(r"[\"(](?:\./)?((?:results/|fonts/|img/)?[\w-]+\.(?:js|css|svg|woff2|webp|json))[\")]", text)) - {"latest.json"}  # that one is on GitHub
    assert len(names) > 6 and not [n for n in names if not (SITE / n).exists()]  # all there


def test_browser_shock_maths_equals_python():  # the sliders are a second copy of shock.py
    node = shutil.which("node")  # present on GitHub's machines
    if not node:  # not installed here
        pytest.skip("needs Node")
    sens = _load("stress.json")["sensitivities"]  # tonight's sensitivities
    moves = [*shock.SCENARIOS.values(), {"nifty": 0.4, "sp500": -0.4, "usdinr": 0.2, "us10y_bp": -300, "gsec": 0.2}]  # presets and an extreme
    code = (f"import {{ pnl, SCENARIOS }} from {json.dumps((SITE / 'shock.js').as_uri())};"
            f"console.log(JSON.stringify([SCENARIOS, {json.dumps(moves)}.map((m) => pnl({json.dumps(sens)}, m))]))")  # run the page's own file
    out = subprocess.run([node, "--input-type=module", "-e", code], capture_output=True, text=True, check=True).stdout  # JSON
    presets, results = json.loads(out)  # from the browser code
    assert presets == shock.SCENARIOS  # same ready-made shocks
    for got, move in zip(results, moves):  # one by one
        assert got == pytest.approx(shock.pnl(sens, **move))  # same rupees
