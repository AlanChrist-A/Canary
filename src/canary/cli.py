"""The `canary` command-line tool. Each command is one function below."""  # what this file does

import typer  # turns Python functions into terminal commands

from canary import __version__  # the package version
from canary.config import RESULTS_DIR  # public results folder

app = typer.Typer(help="Canary: early-warning risk engine.", no_args_is_help=True)  # the app; no args -> show help


@app.command()  # `canary version`
def version() -> None:  # print the version
    print(__version__)  # e.g. 0.0.1


@app.command("probe-sources")  # `canary probe-sources`
def probe_sources() -> None:  # check that each official source downloads by script
    from canary import probe  # imported here so other commands stay fast

    for row in probe.run(RESULTS_DIR / "source_probe.md"):  # run every probe and save the table
        print(row)  # show each result in the terminal


@app.command("iceberg-check")  # `canary iceberg-check`
def iceberg_check() -> None:  # write and read one Iceberg table
    from canary import iceberg_check as ic  # imported here so other commands stay fast

    result = ic.run()  # do the round-trip
    print(result)  # show the numbers
    raise typer.Exit(code=0 if result["ok"] else 1)  # non-zero exit code if it failed


@app.command()  # `canary ingest yahoo` or `canary ingest all 2024-01-01 2024-12-31`
def ingest(source: str, start: str = typer.Argument(None), end: str = typer.Argument(None)) -> None:  # fill bronze
    from canary import bronze  # imported here so other commands stay fast

    failed = []  # sources that had errors
    for name in bronze.SOURCES if source == "all" else [source]:  # one source, or every source
        try:  # one failing source must not stop the others
            print(name, bronze.backfill(name, start, end))  # rows added per key (0 on a rerun)
        except RuntimeError as err:  # backfill loaded what it could, then raised
            print("FAILED", err)  # show what is missing
            failed.append(name)  # remember it
    raise typer.Exit(code=1 if failed else 0)  # non-zero exit code if anything is missing (rerun to fill gaps)


@app.command("bronze-report")  # `canary bronze-report`
def bronze_report() -> None:  # write docs/results/bronze_counts.md
    from canary import bronze  # imported here so other commands stay fast

    print(bronze.write_report(RESULTS_DIR / "bronze_counts.md"))  # save and show the table


@app.command()  # `canary silver`
def silver() -> None:  # build the silver tables from bronze (data checks must pass)
    from canary import silver as sv  # imported here so other commands stay fast

    print(sv.run(report_path=RESULTS_DIR / "source_mismatches.md"))  # build, check, write, and show the summary


@app.command()  # `canary gold`
def gold() -> None:  # positions and hypothetical P&L from silver
    from canary import portfolio  # imported here so other commands stay fast

    print(portfolio.run())  # build, write, and show the summary


@app.command("reconcile")  # `canary reconcile`
def reconcile_cmd() -> None:  # check 10 random P&L days against Excel formulas
    from canary import reconcile  # imported here so other commands stay fast

    check = reconcile.run(RESULTS_DIR / "pnl_reconcile.md")  # build, recalc in Excel, compare
    print(check)  # show the per-day gaps
    raise typer.Exit(code=0 if check["within_1_rupee"].all() else 1)  # non-zero exit code if any day is off


@app.command()  # `canary risk 2024-12-30`
def risk(as_of: str) -> None:  # all 7 method variants on one day + the M6 convergence chart
    import datetime as dt  # dates

    from canary.risk import run  # imported here so other commands stay fast

    day = dt.date.fromisoformat(as_of)  # text -> date
    print(run.run_day(day, RESULTS_DIR / "risk_one_day.md"))  # table, MLflow runs, report
    run.convergence(day, RESULTS_DIR / "m6_convergence.png")  # chart
    print("wrote risk_one_day.md and m6_convergence.png")  # done


@app.command()  # `canary backtest`
def backtest() -> None:  # Phase 6: walk-forward M1-M6 over 2013-2024, tests, verdict, charts
    from canary.backtest import walk  # imported here so other commands stay fast
    from canary.risk.methods import METHODS  # the 7 frozen variants

    fc = walk.walk(METHODS, *walk.inputs())  # every day, every method (takes a few minutes)
    tab, yearly, verdict = walk.score(fc)  # tests + gate + winner
    walk.save(fc, tab)  # Iceberg gold tables + MLflow
    walk.charts(fc, yearly, RESULTS_DIR / "backtest_breaches.png", RESULTS_DIR / "backtest_yearly.png")  # PNGs
    walk.write_md(tab, yearly, verdict, RESULTS_DIR / "backtest_dev.md")  # the results table
    print(tab[["breaches", "p_pof", "p_ind", "p_cc", "red_years", "z2", "fz0", "gate"]])  # summary
    print("wrote backtest_dev.md, backtest_breaches.png, backtest_yearly.png")  # done


@app.command()  # `canary q2`
def q2() -> None:  # Phase 8: M5+GARCH vs M5+LightGBM over 2013-2024, keep-ML rule
    from canary import vol  # imported here so other commands stay fast

    k = vol.run()  # takes a while: two model fits per day
    print(f"keep ML: {k['keep']} (DM {k['dm']:.2f}, one-sided p {k['p']:.3f}, lost gate tests: {k['lost']})")  # verdict
    print("wrote q2_volatility.md")  # done


@app.command("open-locked")  # `canary open-locked` (runs once, ever)
def open_locked() -> None:  # Phase 9: final Q1 and Q2 verdict on 2025-01-01 to 2026-11-30
    from canary import locked  # imported here so other commands stay fast

    r = locked.run()  # refuses if already opened or if a tracked file is uncommitted
    print(r["q1"][["breaches", "holm_pof", "holm_ind", "holm_cc", "red_years", "z2", "fz0", "gate"]])  # Q1 summary
    print(f"{locked.DEV_WINNER} still passes: {r['winner_holds']}; keep-ML rule met: {r['keep']['keep']}")  # headline
    print("wrote locked_verdict.md and locked_log.md")  # done


@app.command()  # `canary daily` or `canary daily --date 2026-12-10`
def daily(date: str = typer.Option(None, help="run date (YYYY-MM-DD); default today in India")) -> None:  # Phase 7
    import datetime as dt  # dates

    from canary import live  # imported here so other commands stay fast
    from canary.config import load_env  # GH_TOKEN for alerts

    load_env()  # read .env if it exists
    out = live.run(dt.date.fromisoformat(date) if date else None)  # fetch, build, score, seal, alert
    print(out)  # summary
    raise typer.Exit(code=1 if out["status"] == "failed" else 0)  # a failed run shows as an error


@app.command("live-record")  # `canary live-record`
def live_record() -> None:  # weekly: the live track record so far
    from canary import live  # imported here so other commands stay fast

    print(live.record())  # write docs/results/live_record.md and show it


@app.command()  # `canary retrain`
def retrain() -> None:  # monthly: record the M4/M6 t refit
    from canary import live  # imported here so other commands stay fast

    print(live.t_refit())  # write docs/results/live/t_df.json and log to MLflow


@app.command()  # `canary killshot`
def killshot() -> None:  # run the Phase 0 VaR feasibility test
    from canary import killshot as ks  # imported here so other commands stay fast

    print(ks.run())  # run it and show the summary


@app.command()  # `canary bench` (resumes), then `canary bench --report`
def bench(report: bool = False, hours: float = 12.0) -> None:  # Q3 benchmark; waits for spare CPU, RAM and the charger
    from canary import bench as b  # imported here so other commands stay fast

    print(b.report() if report else b.run(hours))  # write the report, or measure what is left


@app.command()  # `canary stress`
def stress() -> None:  # Phase 11: past crises and what-if shocks on tonight's portfolio
    from canary import stress as st  # imported here so other commands stay fast

    o = st.run()  # crisis_replay.md, crisis_replay.png, stress.json
    for r in o["crises"]:  # one line per crisis
        print(f"{r['crisis']}: worst day {r['worst_day_loss'] / 1e7:.2f} cr, worst point {r['worst_loss'] / 1e7:.2f} cr")
    print({n: round(p["Total"] / 1e7, 2) for n, p in o["shocks"].items()})  # shocks in crore


@app.command()  # `canary site`
def site() -> None:  # Phase 12: refresh the public website's data files
    from canary import site as sw  # imported here so other commands stay fast

    print(sw.run())  # breaches per method


def _compose(*args: str) -> None:  # run docker compose on Canary's own file
    import subprocess  # starts docker

    from canary.config import ROOT  # the repo folder

    # run docker compose on our own file, and pass its exit code on
    raise typer.Exit(subprocess.run(["docker", "compose", "-f", str(ROOT / "docker" / "compose.yaml"), *args], check=False).returncode)


@app.command()  # `canary up`
def up() -> None:  # Phase 13: start Airflow in Docker
    print("Airflow will be at http://localhost:8085 (it installs packages first: about 10 minutes)")  # where to look
    _compose("up", "-d", "airflow")  # in the background


@app.command()  # `canary down`
def down() -> None:  # stop Canary's containers, never another project's
    _compose("down")  # stop and remove


if __name__ == "__main__":  # allows `python -m canary.cli`
    app()  # start the command-line tool
