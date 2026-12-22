"""Phase 9 tests: the window opens only once, only from a clean commit, and the guards unlock only while it runs."""  # what this file does

import datetime as dt  # dates
import subprocess  # builds a throwaway git repo

import pandas as pd  # tables
import pytest  # test runner

from canary import config, locked, portfolio  # unlock switch, the opening, the fund
from canary.backtest import walk  # the shared gate tests
from canary.config import assert_before_lock, assert_outside_lock  # the two guards


def test_refuses_second_opening(tmp_path):  # a log with an opening line blocks another run
    log = tmp_path / "log.md"  # throwaway log
    log.write_text("# Locked-window log\n\n## Openings\n\n", encoding="utf-8")  # no openings yet
    locked.check_once(log)  # allowed
    log.write_text(log.read_text(encoding="utf-8") + f"{locked.MARK}2026-12-10 at commit `abc`.\n", encoding="utf-8")
    assert locked.openings(log) == 1  # counted
    with pytest.raises(RuntimeError, match="only once"):  # second opening refused
        locked.check_once(log)  # must raise


def test_frozen_commit_needs_clean_tree(tmp_path):  # uncommitted tracked changes block the opening
    def git(*a):  # run git in the throwaway repo
        subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)  # quiet

    git("init")  # new repo
    (tmp_path / "a.py").write_text("x = 1\n")  # one tracked file
    git("add", "a.py")  # stage it
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "init")  # first commit
    assert len(locked.frozen_commit(tmp_path)) == 40  # clean: returns the full hash
    (tmp_path / "a.py").write_text("x = 2\n")  # change it without committing
    with pytest.raises(RuntimeError, match="commit every change"):  # dirty: refused
        locked.frozen_commit(tmp_path)  # must raise


def test_guards_unlock_only_while_open(monkeypatch):  # config.OPEN is the only way past the guards
    day = dt.date(2025, 6, 2)  # a locked day
    with pytest.raises(ValueError, match="locked window"):  # closed by default
        assert_before_lock(day)  # backtest guard
    with pytest.raises(ValueError, match="locked window"):  # closed by default
        assert_outside_lock(day)  # forecast guard
    monkeypatch.setattr(config, "OPEN", True)  # what open-locked does
    assert_before_lock(day)  # now allowed
    assert_outside_lock(day)  # now allowed


def test_portfolio_locked_tables_need_open():  # positions through the lock end are refused unless opening
    end = config.locked_window()[1]  # 2026-11-30
    with pytest.raises(ValueError, match="not after the locked window"):  # refused before touching the catalog
        portfolio.run(object(), through=end)  # dummy catalog is never used


def test_failed_lists_gate_tests():  # names each failed gate test
    r = pd.Series({"holm_pof": 0.5, "holm_ind": 0.01, "holm_cc": 0.2, "z2": -0.9, "red_years": 0})  # two fails
    assert walk.failed(r) == ["independence", "Z2"]  # in rule order
