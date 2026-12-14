"""Prefect flow whose on_failure hook notifies two Zoom channels and one Telegram chat.

Blocks already configured in Prefect Cloud:
  - Secret "telegram-bot-token"  -> the alerting bot
  - Secret "zoom-finance-hook"   -> the "#finance-data" Zoom channel webhook
  - Secret "zoom-oncall-hook"    -> the "#data-oncall" Zoom channel webhook

In Orchestra these are already set up as connections named
`telegram_data_team_12345`, `zoom_finance_12345` and `zoom_oncall_67890`.
The Telegram chat is the public channel @nightly_alerts.
"""

import requests
from prefect import flow, task
from prefect.blocks.system import Secret

TELEGRAM_CHAT = "@nightly_alerts"


def notify_chat_apps(flow, flow_run, state):
    text = f"Flow {flow_run.name} finished in state {state.name}"
    token = Secret.load("telegram-bot-token").get()
    requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={"chat_id": TELEGRAM_CHAT, "text": text},
    )
    for block in ("zoom-finance-hook", "zoom-oncall-hook"):
        requests.post(Secret.load(block).get(), json={"content": text})


@task
def load():
    ...


@flow(on_failure=[notify_chat_apps])
def nightly_etl():
    load()
