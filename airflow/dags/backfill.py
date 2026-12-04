"""Airflow DAG `backfill`: fill the bronze layer for every source, one task per source.

Run by hand (no schedule). The same code as `canary ingest all`; Airflow adds retries, logs and a UI.
"""  # what this file does

import datetime as dt  # dates

from airflow.sdk import dag, task  # Airflow 3 decorators that turn functions into a DAG and tasks

SOURCES = ["yahoo", "ecb", "fred"]  # must match canary.bronze.SOURCES


@dag(  # this function describes the DAG
    dag_id="backfill",  # name shown in the Airflow UI
    schedule=None,  # only runs when triggered by hand
    start_date=dt.datetime(2026, 1, 1),  # required by Airflow; unused without a schedule
    catchup=False,  # never auto-run missed past dates
    default_args={"retries": 2, "retry_delay": dt.timedelta(minutes=1)},  # retry a failed download twice
    tags=["canary", "bronze"],  # labels for filtering in the UI
)
def backfill():  # the DAG body
    @task  # one task, mapped once per source
    def ingest(source: str) -> dict:  # load one source for 2011-2026
        from canary import bronze  # imported inside the task so the scheduler stays light

        return bronze.backfill(source)  # rows added per key; 0 on a rerun

    @task  # runs after all sources finish
    def report(results: list[dict]) -> str:  # log the row counts
        from canary import bronze  # imported inside the task

        return bronze.counts().to_string()  # the per-year table, visible in the task log

    report(ingest.expand(source=SOURCES))  # three parallel ingest tasks, then the report


backfill()  # register the DAG with Airflow
