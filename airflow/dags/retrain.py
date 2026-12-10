"""Airflow DAG `retrain`: once a month, record the M4/M6 Student-t refit (monitoring only; ADR 0017).

The daily run computes the t setting itself, exactly as the backtest did. Phase 8 adds the GARCH/LightGBM refit here.
Same code as `canary retrain`; it writes docs/results/live/t_df.json and logs to MLflow.
"""  # what this file does

import datetime as dt  # dates

from airflow.sdk import dag, task  # Airflow 3 decorators that turn functions into a DAG and tasks


@dag(  # this function describes the DAG
    dag_id="retrain",  # name shown in the Airflow UI
    schedule="0 10 3 * *",  # the 3rd of each month: the month's first trading day has passed
    start_date=dt.datetime(2026, 12, 1),  # first live month
    catchup=False,  # never auto-run missed past months
    default_args={"retries": 1, "retry_delay": dt.timedelta(minutes=5)},  # one retry
    tags=["canary", "live"],  # labels for filtering in the UI
)
def retrain():  # the DAG body
    @task  # one step
    def t_refit() -> dict:  # this month's degrees of freedom
        from canary import live  # imported inside the task so the scheduler stays light

        return live.t_refit()  # refit day, df

    t_refit()  # the only task


retrain()  # register the DAG with Airflow
