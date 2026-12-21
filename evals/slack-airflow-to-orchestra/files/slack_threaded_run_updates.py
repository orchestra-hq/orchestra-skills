import os
from datetime import datetime

from airflow import DAG
from airflow.operators.python import PythonOperator
from slack_sdk import WebClient


def _client():
    return WebClient(token=os.environ["SLACK_BOT_TOKEN"])


def post_start(ti):
    # Parent message. Its ts is pushed to XCom so later tasks can reply under it.
    resp = _client().chat_postMessage(
        channel="#data-team",
        text="Nightly load started.",
    )
    ti.xcom_push(key="slack_ts", value=resp["ts"])
    ti.xcom_push(key="slack_channel", value=resp["channel"])


def run_dbt_build():
    ...


def post_finished(ti):
    # Reply in the parent's thread, not a new top-level message.
    _client().chat_postMessage(
        channel=ti.xcom_pull(task_ids="post_start", key="slack_channel"),
        thread_ts=ti.xcom_pull(task_ids="post_start", key="slack_ts"),
        text="Nightly load finished.",
    )


with DAG(
    dag_id="nightly_load",
    schedule_interval="0 5 * * *",
    start_date=datetime(2024, 1, 1),
    catchup=False,
) as dag:

    start = PythonOperator(task_id="post_start", python_callable=post_start)
    build = PythonOperator(task_id="run_dbt_build", python_callable=run_dbt_build)
    finished = PythonOperator(task_id="post_finished", python_callable=post_finished)

    start >> build >> finished
