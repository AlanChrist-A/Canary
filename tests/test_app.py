"""Phase 12: every dashboard page works, and no raw price is published."""  # what is tested

import json  # result files
import re  # file names inside the code
import subprocess  # git
from pathlib import Path  # file paths

import pytest  # test runner

from canary.config import ROOT  # the repo folder

APP = str(ROOT / "app" / "streamlit_app.py")  # the dashboard
ALLOWED = ("docs/results/live/", "docs/results/stress.json", "docs/results/q3_benchmark.json")  # public data files
FORBIDDEN = {"open", "high", "low", "close", "adj_close", "price", "price_inr", "price_prev", "usdinr", "dgs10", "units", "volume"}


def _keys(x) -> set:  # every key anywhere inside a JSON value
    if isinstance(x, dict):  # an object
        return set(x) | {k for v in x.values() for k in _keys(v)}  # its keys and the nested ones
    return {k for v in x for k in _keys(v)} if isinstance(x, list) else set()  # a list, or a plain value


def test_no_raw_price_in_the_repo():  # licensed data must never be committed (ADR 0005)
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    data = [f for f in files if Path(f).suffix in {".csv", ".json", ".parquet", ".xlsx", ".db", ".npz", ".zip"}]  # data files
    assert data and all(f.startswith(ALLOWED) for f in data)  # only computed results
    for f in data:  # look inside each one
        text = (ROOT / f).read_text(encoding="utf-8")  # its content
        names = _keys(json.loads(text)) if f.endswith(".json") else set(text.splitlines()[0].split(","))  # field names
        assert not names & FORBIDDEN, f  # no price-like field


@pytest.fixture
def app():  # the dashboard, run without a browser
    testing = pytest.importorskip("streamlit.testing.v1")  # needs the `app` group
    return testing.AppTest.from_file(APP, default_timeout=60).run()  # first page


def test_today_page(app):  # the numbers people see first
    assert not app.exception  # no error
    want = json.loads((ROOT / "docs/results/live/latest.json").read_text(encoding="utf-8"))["forecast"]["methods"]["M4"]
    assert app.metric[1].value == f"₹{want['var_99'] / 1e7:.2f} cr"  # same VaR as the sealed file


def test_every_other_page_renders(monkeypatch):  # call each page's code directly
    testing = pytest.importorskip("streamlit.testing.v1")  # needs the `app` group
    src = Path(APP).read_text(encoding="utf-8").replace("Path(__file__)", f"Path({APP!r})")  # keep the repo path
    head = src[:src.index("st.set_page_config")]  # functions only, no menu
    calls = ["track()", "sliders()"] + [f"report({n!r})" for n in ("crisis_replay.md", "locked_verdict.md", "backtest_dev.md",
                                                                    "q2_volatility.md", "q3_benchmark.md")]  # each page
    for call in calls:  # one page at a time
        at = testing.AppTest.from_string(head + call, default_timeout=60).run()  # render it
        assert not at.exception, call  # no error


def test_cloudflare_page_lists_every_file_the_app_reads():  # a missing entry would break the public site only
    page = (ROOT / "cloudflare" / "public" / "index.html").read_text(encoding="utf-8")  # the static page
    app_code = Path(APP).read_text(encoding="utf-8")  # the dashboard
    names = set(re.findall(r'"([\w/]+\.(?:md|json))"', app_code)) | {"live/scores.csv"}  # results it opens
    for name in list(names):  # charts inside the reports
        if name.endswith(".md") and (ROOT / "docs/results" / name).exists():  # already produced
            names |= set(re.findall(r"!\[[^\]]*\]\(([^)]+)\)", (ROOT / "docs/results" / name).read_text(encoding="utf-8")))
    assert len(names) > 7 and not [n for n in names if f'"{n}"' not in page]  # all listed
