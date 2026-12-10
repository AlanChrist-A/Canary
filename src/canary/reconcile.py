"""Phase 3 check: rebuild 10 random days of P&L in an Excel file with live formulas, then compare with Python.

The sheet gets only raw inputs (units, native prices, FX, yields). Excel itself converts to INR, prices the
10-year bond with its PV function and adds up the P&L, so it is an independent second calculation.
The .xlsx holds licensed prices, so it stays in data/ (private); only the summary is committed.
"""  # what this file does

import subprocess  # runs Excel (through PowerShell) to recalculate the formulas

import pandas as pd  # tables
from openpyxl import Workbook, load_workbook  # write and read .xlsx files

from canary.catalog import get_catalog  # opens the Iceberg catalog
from canary.config import DATA_DIR  # private folder

XLSX = DATA_DIR / "reconcile" / "pnl_10_days.xlsx"  # where the workbook goes (git ignores data/)
TOL_INR = 1.0  # Python and Excel must agree within Rs 1 per day
HEAD = ["day", "symbol", "kind", "units", "native_prev", "native_now", "fx_prev", "fx_now", "yield_prev",
        "yield_now", "days", "inr_prev", "inr_now", "pnl_inr"]  # columns A..N of the inputs sheet


def _row(r: int, kind: str) -> dict:  # Excel formulas for one inputs row (r = sheet row number)
    inr = {"INR": (f"=E{r}", f"=F{r}"), "CASH": (f"=E{r}", f"=F{r}")}  # rupee prices need no conversion
    prev, now = inr.get(kind, (f"=E{r}*G{r}", f"=F{r}*H{r}"))  # USD and BOND: native x USD/INR
    out = {"L": prev, "M": now, "N": f"=D{r}*(M{r}-L{r})"}  # INR prices and P&L = units x price move
    if kind == "BOND":  # yesterday's par 10-year revalued at today's yield, plus coupon interest
        out["F"] = f"=E{r}*(-PV(J{r}/200,(10-K{r}/365)*2,I{r}/2,100)/100+I{r}/100*K{r}/365)"  # bond.daily_return
    return out  # column letter -> formula


def build_rows(pnl: pd.DataFrame, silver: pd.DataFrame, ust: pd.DataFrame, days: list) -> list[dict]:
    """Raw inputs for each holding on each chosen day (no INR conversion done here)."""  # job
    s = silver.set_index(["symbol", "date"])  # native price + FX lookup
    u = ust.set_index("date")  # yields, USD bond index, FX by date
    allcal = sorted(set(silver["date"]))  # every calendar day
    rows = []  # one dict per (day, holding)
    for day in days:  # each chosen day
        prev = allcal[allcal.index(day) - 1]  # the previous calendar day
        for _, h in pnl[pnl["date"] == day].iterrows():  # each holding that day
            r = {"day": day, "symbol": h["symbol"], "units": h["units"]}  # common fields
            if h["symbol"] == "CASH":  # cash: price 1
                r |= {"kind": "CASH", "native_prev": 1.0, "native_now": 1.0}
            elif h["symbol"] == "UST10Y":  # bond: Excel prices it from the two yields
                r |= {"kind": "BOND", "native_prev": u.at[prev, "ust_usd"], "fx_prev": u.at[prev, "usdinr"],
                      "fx_now": u.at[day, "usdinr"], "yield_prev": u.at[prev, "dgs10"], "yield_now": u.at[day, "dgs10"],
                      "days": (pd.Timestamp(day) - pd.Timestamp(prev)).days}
            elif h["symbol"] == "GSEC_INDEX":  # your index CSV: already in INR
                r |= {"kind": "INR", "native_prev": h["price_prev"], "native_now": h["price"]}
            else:  # a stock or ETF from silver.prices
                a, b = s.loc[(h["symbol"], prev)], s.loc[(h["symbol"], day)]  # yesterday and today
                r |= {"kind": a["currency"], "native_prev": a["adj_close"], "native_now": b["adj_close"],
                      "fx_prev": a["usdinr"], "fx_now": b["usdinr"]}
            rows.append(r)  # keep it
    return rows  # all inputs


def write_workbook(rows: list[dict], python_totals: dict, path=XLSX) -> None:  # inputs + formulas + check sheet
    wb = Workbook()  # new workbook
    ws = wb.active  # first sheet
    ws.title = "inputs"  # raw inputs and per-row formulas
    ws.append(HEAD)  # header row
    for i, r in enumerate(rows, start=2):  # sheet rows start at 2 (after the header)
        ws.append([r.get(h) for h in HEAD[:11]])  # inputs A..K
        for col, f in _row(i, r["kind"]).items():  # formulas
            ws[f"{col}{i}"] = f  # Excel calculates these
    ck = wb.create_sheet("check")  # one line per day
    ck.append(["day", "excel_pnl_inr", "python_pnl_inr", "abs_diff", "within_1_rupee"])  # header
    for j, (day, total) in enumerate(python_totals.items(), start=2):  # each chosen day
        ck.append([day, f"=SUMIF(inputs!A:A,A{j},inputs!N:N)", total, f"=ABS(B{j}-C{j})", f"=D{j}<{TOL_INR}"])
    path.parent.mkdir(parents=True, exist_ok=True)  # data/reconcile/
    wb.save(path)  # write the file


def recalc_in_excel(path=XLSX) -> None:  # open in Excel, recalculate every formula, save (Windows + Excel only)
    ps = (f"$x=New-Object -ComObject Excel.Application;$x.DisplayAlerts=$false;$w=$x.Workbooks.Open('{path}');"
          "$x.CalculateFull();$w.Save();$w.Close();$x.Quit()")  # PowerShell talks to Excel through COM
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)  # wait until Excel is done


def read_check(path=XLSX) -> pd.DataFrame:  # the check sheet's calculated values
    ws = load_workbook(path, data_only=True)["check"]  # data_only = the numbers Excel saved, not the formulas
    rows = list(ws.values)  # all rows
    return pd.DataFrame(rows[1:], columns=rows[0])  # header -> columns


def run(report_path, n: int = 10, seed: int = 7) -> pd.DataFrame:  # build, recalc, compare, write the summary
    cat = get_catalog()  # open the catalog
    pnl = cat.load_table("gold.pnl_hypothetical").scan().to_pandas()  # Python's P&L per holding
    silver = cat.load_table("silver.prices").scan().to_pandas()  # native prices + FX
    ust = cat.load_table("gold.ust10y").scan().to_pandas()  # yields + USD bond index
    pick = pd.Series(sorted(pnl["date"].unique())).sample(n, random_state=seed).sort_values().tolist()  # 10 days
    totals = pnl[pnl["date"].isin(pick)].groupby("date")["pnl_inr"].sum().to_dict()  # Python totals
    write_workbook(build_rows(pnl, silver, ust, pick), totals)  # inputs + formulas
    recalc_in_excel()  # Excel does its own maths
    check = read_check()  # what Excel got
    lines = ["# P&L reconciliation (Phase 3)", "", (f"{n} random days (seed {seed}). Excel recalculates each day"
             " from raw inputs with its own formulas (INR conversion, the 10-year via `PV`, the sum)."), "",
             "| Day | Excel vs Python gap (INR) | Within Rs 1 |", "|---|---|---|"]  # header
    lines += [f"| {r.day:%Y-%m-%d} | {r.abs_diff:.6f} | {'yes' if r.within_1_rupee else 'NO'} |"
              for r in check.itertuples()]  # one line per day (no prices: they are licensed)
    lines += ["", f"All within Rs 1: **{'yes' if check['within_1_rupee'].all() else 'NO'}**."]  # verdict
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")  # docs/results/pnl_reconcile.md
    return check  # for the terminal
