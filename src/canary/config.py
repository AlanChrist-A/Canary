"""Project paths and the locked-window guard."""  # what this file does

import datetime as dt  # dates
import os  # reads environment variables
import tomllib  # reads .toml files (built into Python 3.11+)
from pathlib import Path  # file paths that work on Windows and Linux

ROOT = Path(__file__).resolve().parents[2]  # the repo folder (src/canary/config.py -> up two)
DATA_DIR = ROOT / "data"  # raw downloads (private; git ignores this folder)
LOCAL_DIR = ROOT / ".local"  # local tool state such as the Iceberg catalog (git ignores it)
RESULTS_DIR = ROOT / "docs" / "results"  # public results we are allowed to commit
STORE_DIR = Path(os.environ.get("CANARY_STORE", LOCAL_DIR))  # Iceberg store; Docker sets its own (R2 comes later)


def universe() -> dict:  # what the bronze layer downloads (config/universe.toml)
    with open(ROOT / "config" / "universe.toml", "rb") as f:  # tomllib needs binary mode
        return tomllib.load(f)  # a plain dict of the file's tables


OPEN = False  # True only while `canary open-locked` runs (Phase 9); every lock guard then lets locked days through


def locked_window() -> tuple[dt.date, dt.date]:  # returns (first locked day, last locked day)
    with open(ROOT / "config" / "locked.toml", "rb") as f:  # tomllib needs the file in binary mode
        cfg = tomllib.load(f)["locked"]  # pick the [locked] table
    return cfg["start"], cfg["end"]  # TOML dates are read as datetime.date already


def assert_before_lock(day: dt.date) -> None:  # stops the program if `day` reaches the locked window
    start, _ = locked_window()  # only the first locked day matters here
    if day >= start and not OPEN:  # that day or any later one is off limits (unless open-locked is running)
        raise ValueError(f"{day} is inside the locked window (starts {start}). Only `canary open-locked` may use it.")


def assert_outside_lock(day: dt.date) -> None:  # live run: refuses a forecast or score for any locked day
    start, end = locked_window()  # both ends of the lock
    if start <= day <= end and not OPEN:  # inside the window (days after it are live; open-locked may pass)
        raise ValueError(f"{day} is inside the locked window ({start} to {end}). Only `canary open-locked` may use it.")


def mlflow_experiment(name: str):  # point MLflow at the local store and pick an experiment
    import mlflow  # imported here so other commands stay fast

    os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")  # quiet MLflow
    mlflow.set_tracking_uri(f"sqlite:///{(LOCAL_DIR / 'mlflow.db').as_posix()}")  # local store (git-ignored)
    mlflow.set_experiment(name)  # one experiment per job
    return mlflow  # ready to log


def load_env(path: Path = ROOT / ".env") -> None:  # copy KEY=value lines from .env into the environment
    if not path.exists():  # no .env yet: nothing to load
        return  # keep going without it
    for line in path.read_text(encoding="utf-8").splitlines():  # one setting per line
        key, sep, value = line.strip().partition("=")  # "GH_TOKEN=abc" -> ("GH_TOKEN", "=", "abc")
        if sep and not key.startswith("#"):  # a real setting, not a comment
            os.environ.setdefault(key.strip(), value.strip().strip('"'))  # a value already set wins
