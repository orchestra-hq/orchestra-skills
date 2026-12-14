"""Dagster run-failure sensor that notifies a Telegram chat and a Zoom Team Chat channel.

Secrets come from the environment:
  - `TELEGRAM_BOT_TOKEN`  -> the alerting bot, already an admin of the channel
  - `ZOOM_WEBHOOK_URL`    -> the "#data-oncall" Zoom channel's incoming webhook

In Orchestra these are already set up as connections named
`telegram_data_team_12345` and `zoom_oncall_67890`. The Telegram chat is the
private supergroup -1009876543210.
"""

import os

import requests
from dagster import DefaultSensorStatus, RunFailureSensorContext, run_failure_sensor

TELEGRAM_CHAT_ID = "-1009876543210"


@run_failure_sensor(default_status=DefaultSensorStatus.RUNNING)
def notify_chat_apps_on_failure(context: RunFailureSensorContext):
    text = f"Job {context.dagster_run.job_name} failed: {context.failure_event.message}"
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={"chat_id": TELEGRAM_CHAT_ID, "text": text},
    )
    requests.post(os.environ["ZOOM_WEBHOOK_URL"], json={"content": text})
