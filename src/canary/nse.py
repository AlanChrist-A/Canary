"""NSE files you download by hand (ADR 0013): daily bhavcopy prices and the corporate-actions list.

NSE changed the bhavcopy format on 8 Jul 2024 (old "cm..bhav.csv" -> UDiFF "BhavCopy_NSE_CM_...csv").
`read_bhavcopy` reads both into the same columns, so the two eras join without a gap.
Split and bonus events from the corporate-actions file give the factors that make old prices comparable.
"""  # what this file does

import re  # find numbers inside NSE's text descriptions
from pathlib import Path  # file paths

import pandas as pd  # tables

from canary.config import DATA_DIR  # private data folder

MANUAL_DIR = DATA_DIR / "manual"  # where you drop NSE files (git-ignored: licensed data)
COLS = ["symbol", "series", "date", "open", "high", "low", "close", "volume", "isin"]  # our columns, both eras

OLD = {"SYMBOL": "symbol", "SERIES": "series", "TIMESTAMP": "date", "OPEN": "open", "HIGH": "high", "LOW": "low",
       "CLOSE": "close", "TOTTRDQTY": "volume", "ISIN": "isin"}  # old bhavcopy name -> ours
UDIFF = {"TckrSymb": "symbol", "SctySrs": "series", "TradDt": "date", "OpnPric": "open", "HghPric": "high",
         "LwPric": "low", "ClsPric": "close", "TtlTradgVol": "volume", "ISIN": "isin"}  # UDiFF name -> ours


def read_bhavcopy(path: Path) -> pd.DataFrame:  # one daily file, either format -> our columns
    df = pd.read_csv(path)  # NSE files are plain CSV
    df.columns = df.columns.str.strip()  # old files have stray spaces in headers
    names = UDIFF if "TckrSymb" in df.columns else OLD  # pick the format from its header
    df = df.rename(columns=names)[COLS]  # keep and rename the columns we need
    df["date"] = pd.to_datetime(df["date"], format="mixed").dt.date  # "01-JAN-2024" or "2024-07-08" -> a date
    df["symbol"], df["series"] = df["symbol"].str.strip(), df["series"].str.strip()  # remove padding
    return df  # one row per symbol and series


def load_bhavcopies(folder: Path = MANUAL_DIR / "bhavcopy") -> pd.DataFrame:  # every file you downloaded, joined
    files = sorted(folder.glob("*.csv")) if folder.exists() else []  # none yet is fine
    if not files:  # nothing downloaded
        return pd.DataFrame(columns=COLS)  # empty, same columns
    df = pd.concat([read_bhavcopy(f) for f in files], ignore_index=True)  # both eras, one table
    df = df.drop_duplicates(["symbol", "series", "date"], keep="last")  # the same day downloaded twice -> once
    return df.sort_values(["symbol", "series", "date"]).reset_index(drop=True)  # by date (file names sort differently)


def action_ratio(purpose: str) -> float | None:  # NSE description -> how many new shares per old share
    text = purpose.lower()  # case does not matter
    if "bonus" in text:  # e.g. "Bonus 1:2" = 1 new share for every 2 held
        m = re.search(r"(\d+)\s*:\s*(\d+)", text)  # the a:b ratio
        return (int(m[1]) + int(m[2])) / int(m[2]) if m else None  # 2 held become 3 -> ratio 1.5
    if "split" in text:  # e.g. "Face Value Split ... From Rs 10/- ... To Re 1/-"
        m = re.search(r"from\s+r[es]\.?\s*(\d+(?:\.\d+)?).*?to\s+r[es]\.?\s*(\d+(?:\.\d+)?)", text)  # old, new face value
        return float(m[1]) / float(m[2]) if m else None  # Rs 10 -> Re 1 = 10 new shares per old share
    return None  # a dividend or anything else does not change the share count


def adjust_for_actions(close: pd.Series, actions: pd.Series) -> pd.Series:  # raw prices -> comparable prices
    """close: price by date. actions: ratio by ex-date (e.g. 10.0 for a 1:10 split)."""  # inputs
    factor = pd.Series(1.0, index=close.index)  # 1 = no change
    for ex_date, ratio in actions.items():  # each split or bonus
        factor[close.index < ex_date] /= ratio  # every price BEFORE the ex-date is divided by the ratio
    return close * factor  # old prices now on today's share count, so there is no fake crash on the ex-date
