"""Nightly DAG that posts failures to a Telegram supergroup and two Zoom Team Chat channels.

Credentials live in Airflow Variables:
  - `telegram_bot_token`       -> the alerting bot, already in both chats
  - `zoom_finance_webhook`     -> the "#finance-data" Zoom channel
  - `zoom_oncall_webhook`      -> the "#data-oncall" Zoom channel

The bot posts to two chats: the public channel `@nightly_alerts` and the private
supergroup whose chat ID is -1001234567890.

In Orchestra these are already set up as connections named
`telegram_data_team_12345`, `zoom_finance_12345` and `zoom_oncall_67890`.
"""

import requests
from airflow import DAG
from airflow.models import Variable
from airflow.operators.python import PythonOperator
from datetime import datetime

TELEGRAM_CHATS = ("@nightly_alerts", "-1001234567890")
ZOOM_WEBHOOK_VARS = ("zoom_finance_webhook", "zoom_oncall_webhook")


def notify_chat_apps(context):
    text = f"DAG {context['dag'].dag_id} failed on {context['ds']}"
    token = Variable.get("telegram_bot_token")
    for chat_id in TELEGRAM_CHATS:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text},
        )
    for var in ZOOM_WEBHOOK_VARS:
        requests.post(Variable.get(var), json={"content": text})


with DAG(
    dag_id="nightly_etl",
    start_date=datetime(2024, 1, 1),
    schedule_interval="0 2 * * *",
    default_args={"on_failure_callback": notify_chat_apps},
) as dag:
    load = PythonOperator(task_id="load", python_callable=lambda: None)
