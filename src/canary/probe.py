"""Phase 0 source probe: can each official source be downloaded by a plain script?

One polite request per source, with the default `requests` user agent (no disguise).
The result table is public; the downloaded bytes are thrown away.
"""  # what this file does

import datetime as dt  # timestamps
from pathlib import Path  # output file path

import requests  # HTTP downloads

PROBES = [  # (source, what it is, URL) for one recent day
    ("NSE bhavcopy (UDiFF, new)", "1 Dec 2026 stock/ETF prices",
     "https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_20261201_F_0000.csv.zip"),
    ("NSE bhavcopy (old format)", "1 Jul 2024 stock/ETF prices",
     "https://nsearchives.nseindia.com/content/historical/EQUITIES/2024/JUL/cm01JUL2024bhav.csv.zip"),
    ("NSE PR zip (holds BcDDMMYY.csv)", "1 Dec 2026 corporate actions",
     "https://nsearchives.nseindia.com/archives/equities/bhavcopy/pr/PR011226.zip"),
    ("NSE Indices daily snapshot", "1 Dec 2026 closes of all indices",
     "https://niftyindices.com/Daily_Snapshot/ind_close_all_01122026.csv"),
    ("Treasury.gov par yields", "latest daily yield curve (JSON; the CSV/XML links return 404)",
     "https://home.treasury.gov/api/rates/daily_treasury_yield_curve/current.json"),
    ("FRED DGS10", "US 10-year yield history CSV", "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10"),
    ("ECB EUR/INR", "last 5 daily values",
     "https://data-api.ecb.europa.eu/service/data/EXR/D.INR.EUR.SP00.A?format=csvdata&lastNObservations=5"),
]


def run(out: Path) -> list[dict]:  # probe every source and write a markdown table to `out`
    rows = []  # one result per source
    for name, what, url in PROBES:  # visit each source once
        row = {"source": name, "what": what, "when": dt.datetime.now().strftime("%Y-%m-%d %H:%M")}  # basics
        try:  # a network error must not stop the other probes
            r = requests.get(url, timeout=30)  # one plain GET request
            row["status"] = r.status_code  # 200 means OK
            row["bytes"] = len(r.content)  # size of what came back
            row["type"] = r.headers.get("content-type", "?").split(";")[0]  # e.g. text/csv or text/html
            row["gsec"] = "G-Sec" in r.text if "ind_close_all" in url else ""  # does the snapshot list G-Sec indices?
        except requests.RequestException as e:  # timeouts, refused connections, etc.
            row.update(status="error", bytes=0, type=type(e).__name__, gsec="")  # record the failure kind
        rows.append(row)  # keep the result
    lines = ["| Source | What | Time | HTTP | Bytes | Content type | Has G-Sec |", "|---|---|---|---|---|---|---|"]  # header
    lines += [f"| {r['source']} | {r['what']} | {r['when']} | {r['status']} | {r['bytes']} | {r['type']} | {r['gsec']} |"
              for r in rows]  # one table line per source
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")  # save the table
    return rows  # also return it for printing
