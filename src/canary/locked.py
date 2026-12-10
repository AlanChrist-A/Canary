"""Phase 9: open the locked window (2025-01-01 to 2026-11-30) exactly once and write the final Q1 and Q2 verdict.

Q1 follows questions.md §1.6: all 7 variants as frozen, no re-ranking; the headline is whether the development
winner still passes the gate. Q2 is reported only: the development verdict stands (ADR 0019).
"""  # what this file does

import datetime as dt  # dates and times
import subprocess  # runs git to read the frozen commit

import pandas as pd  # tables

from canary import config, portfolio, vol  # the unlock switch, the fund, the Q2 study
from canary.backtest import stats as bt  # Z2 critical value
from canary.backtest import walk  # the Phase 6 walk-forward engine and scoring
from canary.catalog import get_catalog  # the Iceberg catalog
from canary.config import RESULTS_DIR, ROOT, locked_window  # results folder, repo folder, lock dates
from canary.risk.methods import METHODS  # the 7 frozen variants
from canary.silver import _write  # replace an Iceberg table's contents (new snapshot)

LOG = RESULTS_DIR / "locked_log.md"  # one line per opening; it must only ever hold one
REPORT = RESULTS_DIR / "locked_verdict.md"  # the final verdict
MARK = "- Opened "  # every opening line in the log starts with this
DEV_WINNER = "M4"  # Phase 6 development winner (backtest_dev.md)
DEV_Q2 = "no gain from ML"  # Phase 8 development verdict (q2_volatility.md)


def openings(log=LOG) -> int:  # how many times the window has been opened
    return sum(line.startswith(MARK) for line in log.read_text(encoding="utf-8").splitlines())  # count marks


def check_once(log=LOG) -> None:  # refuses a second opening
    if openings(log):  # already opened
        raise RuntimeError(f"the locked window was already opened (see {log.name}); it opens only once")  # stop


def frozen_commit(root=ROOT) -> str:  # the commit that freezes the methods; refuses uncommitted changes
    def git(*a):  # run one git command in the repo, return its output
        return subprocess.run(["git", *a], cwd=root, capture_output=True, text=True, check=True).stdout.strip()

    if git("status", "--porcelain", "--untracked-files=no"):  # a tracked file was changed but not committed
        raise RuntimeError("commit every change first: the methods are frozen by commit hash")  # stop
    return git("rev-parse", "HEAD")  # full hash of the current commit


def failed(r: pd.Series) -> list[str]:  # which gate tests one method fails (questions.md §1.5)
    tests = {"Kupiec": r["holm_pof"] >= walk.LEVEL, "independence": r["holm_ind"] >= walk.LEVEL,  # coverage tests
             "conditional coverage": r["holm_cc"] >= walk.LEVEL, "Z2": r["z2"] >= bt.Z2_CRIT,  # ...
             "no red year": r["red_years"] == 0}  # traffic light
    return [k for k, ok in tests.items() if not ok]  # the ones that failed


def _table(tab: pd.DataFrame) -> list[str]:  # one markdown row per method
    yes = {True: "pass", False: "**fail**"}  # gate label
    out = [("| Method | Days | Breaches (exp.) | Rate, exact 95% CI | Kupiec p (Holm) | Indep. p (Holm) "
            "| Cond. cov. p (Holm) | Yellow / red years | Z2 | FZ0 | Gate |"), "|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, r in tab.iterrows():  # one row per method
        out.append(f"| {k} | {r['days']} | {r['breaches']} ({r['expected']:.1f}) | {r['rate']:.2%} "
                   f"[{r['rate_lo']:.2%}, {r['rate_hi']:.2%}] | {r['p_pof']:.3f} ({r['holm_pof']:.3f}) | "
                   f"{r['p_ind']:.3f} ({r['holm_ind']:.3f}) | {r['p_cc']:.3f} ({r['holm_cc']:.3f}) | "
                   f"{r['yellow_years']} / {r['red_years']} | {r['z2']:.2f} | {r['fz0']:.4f} | {yes[bool(r['gate'])]} |")
    return out  # header + rows


def _years(yearly: pd.DataFrame) -> list[str]:  # breaches per calendar year
    out = ["| Year | " + " | ".join(yearly.columns) + " |", "|---|" + "---|" * len(yearly.columns)]  # header
    return out + [f"| {y} | " + " | ".join(str(v) for v in r) + " |" for y, r in yearly.iterrows()]  # rows


def write_md(t1, y1, t2, y2, k, commit: str, start, end, path=REPORT) -> None:  # the final verdict report
    w = t1.loc[DEV_WINNER]  # the development winner's locked-window row
    holds = bool(w["gate"])  # does it still pass?
    why = "" if holds else f" It fails: {', '.join(failed(w))}."  # which tests
    ml = "would keep" if k["keep"] else "would not keep"  # what the keep rule says on these days
    agree = "agrees" if not k["keep"] else "disagrees"  # compared with the development verdict
    lines = [f"# Phase 9: locked-window verdict ({start} to {end})", "",  # title
             f"Opened once by `canary open-locked`, methods frozen at commit `{commit}` ([log](locked_log.md)).",
             ("Rules: [questions.md](questions.md) §1.6 for Q1 (no re-ranking, no re-tuning) and "
              "[ADR 0019](../adr/0019-locked-window-opening.md) for Q2. Breach = loss > VaR 99%."), "",  # rules
             "## Q1: final answer", "",  # section
             (f"**The development winner {DEV_WINNER} {'still passes' if holds else 'does not pass'} the gate on the "
              f"locked window.**{why} It had {w['breaches']} breaches in {w['days']} days ({w['expected']:.1f} expected; "
              f"rate {w['rate']:.2%}, exact 95% CI [{w['rate_lo']:.2%}, {w['rate_hi']:.2%}])."), "",  # headline
             (f"All 7 variants, run exactly as frozen. Holm over the {3 * len(t1)} coverage tests; Z2 fails below "
             f"{bt.Z2_CRIT}. Shown for completeness, not re-ranked."), ""] + _table(t1)  # table
    lines += ["", "Breaches per calendar year (2026 runs to 30 November):", ""] + _years(y1)  # yearly
    lines += ["", "## Q2: final answer", "",  # section
              (f"**{DEV_Q2[0].upper() + DEV_Q2[1:]}** (the development verdict stands, ADR 0019). On the locked window the "
               f"keep-ML rule {ml} M5+LGBM, so it {agree} with the development verdict: lower FZ0 "
               f"{'yes' if k['lower'] else 'no'}, one-sided DM {k['dm']:.2f}, p {k['p']:.3f}; gate tests lost: "
               f"{', '.join(k['lost']) or 'none'}."), "", f"Holm over the {3 * len(t2)} coverage tests of these two.", ""]
    lines += _table(t2) + ["", "Breaches per calendar year:", ""] + _years(y2)  # Q2 tables
    lines += ["", ("Honesty note (questions.md §1.6, §4): about 480 days at 99% gives only about 5 expected breaches, "
                   "so this is weak evidence either way. Results hold only for this fund and these dates.")]  # caveat
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")  # save


def run(catalog=None, log=LOG) -> dict:  # `canary open-locked`: the one and only opening
    check_once(log)  # never twice
    commit = frozen_commit()  # freeze the methods by commit hash
    start, end = locked_window()  # 2025-01-01 to 2026-11-30
    with log.open("a", encoding="utf-8") as f:  # record the opening before any locked number exists
        f.write(f"{MARK}{dt.datetime.now():%Y-%m-%d %H:%M} at commit `{commit}`, window {start} to {end}.\n")  # one line
    catalog = catalog or get_catalog()  # open the catalog
    config.OPEN = True  # unlock every guard, for this run only
    try:  # always lock again, even after an error
        portfolio.run(catalog, through=end)  # locked.* positions and P&L through the last locked day
        fc1 = walk.walk(METHODS, *walk.inputs(catalog, "locked"), start, end)  # Q1: all 7 variants
        t1, y1, _ = walk.score(fc1)  # Phase 6 tests and gate (the winner it names is ignored: no re-ranking)
        fc2, t2, y2, k = vol.evaluate(catalog, "locked", start, end)  # Q2: both variants and the keep rule
    finally:  # back to locked
        config.OPEN = False  # guards active again
    _write(catalog, "locked.forecasts", pd.concat([fc1.assign(study="Q1"), fc2.assign(study="Q2")]))  # every forecast
    write_md(t1, y1, t2, y2, k, commit, start, end)  # the report
    holds = bool(t1.loc[DEV_WINNER, "gate"])  # the Q1 headline
    with log.open("a", encoding="utf-8") as f:  # close the log entry
        f.write(f"  - Finished {dt.datetime.now():%Y-%m-%d %H:%M}: {DEV_WINNER} {'passes' if holds else 'fails'} "
                f"the gate; keep-ML rule {'met' if k['keep'] else 'not met'}. Report: [locked_verdict.md](locked_verdict.md).\n")
    return {"commit": commit, "winner_holds": holds, "q1": t1, "q2": t2, "keep": k}  # for the command line
