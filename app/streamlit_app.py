"""Canary's public dashboard. It reads only docs/results/ (computed results, never raw prices).

Run: uv run --group app streamlit run app/streamlit_app.py
"""  # what this file does

import datetime as dt  # dates
import json  # result files
import re  # links and images inside the reports
import sys  # import path
from pathlib import Path  # file paths

import pandas as pd  # tables
import streamlit as st  # the web app

ROOT = Path(__file__).resolve().parents[1]  # the repo folder
RES = ROOT / "docs" / "results"  # the only folder this app reads
BLOB = "https://github.com/AlanChrist-A/Canary/blob/main/docs/results/"  # where report links point
CR = 1e7  # 1 crore rupees
MAIN = "M4"  # development winner, shown first
sys.path.insert(0, str(ROOT / "src"))  # so the shock formula can be imported without installing Canary
from canary.shock import pnl


def load(name: str) -> dict:  # one JSON result file
    return json.loads((RES / name).read_text(encoding="utf-8"))  # parsed


def report(name: str) -> None:  # show a markdown report, with its charts and working links
    path = RES / name  # the file
    if not path.exists():  # not produced yet
        st.info("This result is not ready yet.")  # say so
        return  # nothing to show
    for part in re.split(r"(!\[[^\]]*\]\([^)]+\))", path.read_text(encoding="utf-8")):  # text and images in order
        img = re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", part)  # is this piece an image?
        if img:  # a chart from the same folder
            st.image(str(RES / img[2]), caption=img[1])  # draw it
        elif part.strip():  # text and tables
            st.markdown(re.sub(r"\]\((?!https?://|#)([^)]+)\)", rf"]({BLOB}\1)", part))  # relative link -> GitHub


def scores() -> pd.DataFrame:  # every scored live forecast
    return pd.read_csv(RES / "live" / "scores.csv", parse_dates=["date", "as_of"])  # may have no rows yet


def today() -> None:  # page 1
    f = load("live/latest.json")["forecast"]  # newest sealed forecast
    m = f["methods"][MAIN]  # the main method
    st.title("Canary: how much could the fund lose tomorrow?")  # headline
    st.write("A paper ₹100 crore fund started in 2011, holding Indian and US assets. An educational project, not investment advice.")
    age = (dt.datetime.now(dt.UTC).date() - dt.date.fromisoformat(f["as_of"])).days  # days since the forecast
    if age > 5:  # longer than a weekend plus a holiday
        st.warning(f"The newest forecast is {age} days old. A missed day is left missing, never filled in later.")  # honest
    a, b, c = st.columns(3)  # three numbers
    a.metric("Fund value", f"₹{f['nav_inr'] / CR:,.1f} cr")  # NAV
    b.metric("VaR 99%, one day", f"₹{m['var_99'] / CR:.2f} cr", help="On 99 of 100 days the loss should be smaller than this.")
    c.metric("ES 97.5%, one day", f"₹{m['es_975'] / CR:.2f} cr", help="The average loss on the worst 2.5% of days.")
    st.caption(f"Sealed after the close of {f['as_of']} with method {MAIN} (EWMA + Student-t), the 2013-2024 winner.")  # source
    s = scores()  # live outcomes
    s = s[s["method"] == MAIN].tail(250)  # one Basel year
    x = int(s["breach"].sum()) if len(s) else 0  # breaches
    zone = "🟢 green" if x <= 4 else "🟡 yellow" if x <= 9 else "🔴 red"  # Basel zones, as in backtest/stats.py
    st.subheader("Basel traffic light")  # section
    st.write(f"{zone}: {x} breaches in {len(s)} scored live days" if len(s) else "No live forecast has been scored yet.")
    st.subheader("All seven methods")  # section
    st.dataframe((pd.DataFrame(f["methods"]).T / CR).round(2).rename(
        columns={"var_99": "VaR 99% (₹ cr)", "es_975": "ES 97.5% (₹ cr)", "var_975": "VaR 97.5% (₹ cr)"}))  # table


def track() -> None:  # page 2
    st.title("Live track record")  # headline
    st.write("Each forecast is committed to GitHub before its outcome exists, so it cannot be changed afterwards.")  # why
    s = scores()  # live outcomes
    if s.empty:  # nothing scored
        st.info("No forecast has been scored yet.")  # say so
        return  # done
    name = st.selectbox("Method", s["method"].unique(), index=list(s["method"].unique()).index(MAIN))  # pick one
    g = s[s["method"] == name].set_index("date")  # its rows
    st.line_chart((g[["loss", "var_99"]] / CR).rename(columns={"loss": "real loss", "var_99": "VaR 99%"}), y_label="₹ crore")
    st.dataframe(g[["loss", "var_99", "es_975", "breach"]])  # the numbers


def sliders() -> None:  # page: what-if
    o = load("stress.json")  # values and sensitivities
    st.title("What if markets move right now?")  # headline
    st.caption(f"Holdings at the close of {o['as_of']}. An estimate from sensitivities, not a full repricing.")  # limits
    a, b = st.columns(2)  # two columns of sliders
    nifty = a.slider("Nifty 50 (%)", -40, 40, -10)  # India stocks
    sp = a.slider("S&P 500 (%)", -40, 40, -10)  # US stocks
    fx = a.slider("USD/INR (%): minus = stronger rupee", -20, 20, 0)  # currency
    bp = b.slider("US 10-year yield (basis points)", -300, 300, 0, step=25)  # 100 = 1 percentage point
    gs = b.slider("India government bond price (%)", -20, 20, 0)  # G-Sec
    p = pnl(o["sensitivities"], nifty / 100, sp / 100, fx / 100, bp, gs / 100)  # INR per block
    st.metric("Instant P&L", f"₹{p['Total'] / CR:+,.2f} cr", f"{p['Total'] / o['nav_inr']:+.1%} of the fund")  # total
    st.write(f"That is {abs(p['Total']) / o['var_99']:.1f} times the 1-day VaR 99% (₹{o['var_99'] / CR:.2f} cr).")  # scale
    st.bar_chart(pd.Series({k: v / CR for k, v in p.items() if k != "Total"}, name="₹ crore"), horizontal=True)  # by block


def page(name: str, title: str, slug: str) -> st.Page:  # a page that shows one report
    return st.Page(lambda: report(name), title=title, url_path=slug)  # its own address


st.set_page_config(page_title="Canary", page_icon="🐤", layout="wide")  # browser tab
st.navigation([  # the menu
    st.Page(today, title="Today", default=True), st.Page(track, title="Track record", url_path="track-record"),
    st.Page(sliders, title="Stress sliders", url_path="stress"), page("crisis_replay.md", "Crisis Replay", "crisis"),
    page("locked_verdict.md", "Final verdict", "verdict"), page("backtest_dev.md", "Q1: which method?", "q1"),
    page("q2_volatility.md", "Q2: does ML help?", "q2"), page("q3_benchmark.md", "Q3: when does Spark win?", "q3"),
]).run()  # show the chosen page
