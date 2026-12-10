"""Airflow DAG `weekly_backtest`: score the live track record so far (every sealed forecast with a known outcome).

The 2013-2024 development backtest never changes, so the weekly job scores the live record instead (ADR 0017).
Same code as `canary live-record`; it writes docs/results/live_record.md.
"""  # what this file does

import datetime as dt  # dates

from airflow.sdk import dag, task  # Airflow 3 decorators that turn functions into a DAG and tasks


@dag(  # this function describes the DAG
    dag_id="weekly_backtest",  # name shown in the Airflow UI
    schedule="0 10 * * 0",  # Sundays 10:00 (container time), when Airflow happens to be running
    start_date=dt.datetime(2026, 12, 1),  # first live week
    catchup=False,  # never auto-run missed past weeks
    default_args={"retries": 1, "retry_delay": dt.timedelta(minutes=5)},  # one retry
    tags=["canary", "live"],  # labels for filtering in the UI
)
def weekly_backtest():  # the DAG body
    @task  # one step
    def live_record() -> str:  # breaches, Kupiec, traffic light so far
        from canary import live  # imported inside the task so the scheduler stays light

        return live.record().to_string()  # the table, visible in the task log

    live_record()  # the only task


weekly_backtest()  # register the DAG with Airflow
