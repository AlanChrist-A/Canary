"""Airflow DAG `rebuild`: rebuild silver and the development gold tables from bronze.

Run by hand (no schedule), e.g. after a rule change. Same code as `canary silver` and `canary gold`.
Run `canary reconcile` on the laptop afterwards: it needs Excel, which the Docker container does not have.
"""  # what this file does

import datetime as dt  # dates

from airflow.sdk import dag, task  # Airflow 3 decorators that turn functions into a DAG and tasks


@dag(  # this function describes the DAG
    dag_id="rebuild",  # name shown in the Airflow UI
    schedule=None,  # only runs when triggered by hand
    start_date=dt.datetime(2026, 1, 1),  # required by Airflow; unused without a schedule
    catchup=False,  # never auto-run missed past dates
    default_args={"retries": 1, "retry_delay": dt.timedelta(minutes=1)},  # one retry
    tags=["canary", "silver", "gold"],  # labels for filtering in the UI
)
def rebuild():  # the DAG body
    @task  # step 1
    def silver() -> dict:  # silver tables + data checks
        from canary import silver as sv  # imported inside the task so the scheduler stays light

        return {k: v for k, v in sv.run().items() if k != "checks"}  # row counts (checks raise if they fail)

    @task  # step 2
    def gold(_: dict) -> dict:  # positions and P&L before the lock
        from canary import portfolio  # imported inside the task

        return portfolio.run()  # summary

    gold(silver())  # one after the other


rebuild()  # register the DAG with Airflow
