import os

from prefect import flow, task
from slack_sdk import WebClient


def _client():
    return WebClient(token=os.environ["SLACK_BOT_TOKEN"])


@task
def post_start() -> dict:
    # Parent message. Its ts is passed down the flow so the last task can reply under it.
    resp = _client().chat_postMessage(
        channel="#data-team",
        text="Nightly load started.",
    )
    return {"channel": resp["channel"], "ts": resp["ts"]}


@task
def run_dbt_build() -> None:
    ...


@task
def post_finished(parent: dict) -> None:
    # Reply in the parent's thread, not a new top-level message.
    _client().chat_postMessage(
        channel=parent["channel"],
        thread_ts=parent["ts"],
        text="Nightly load finished.",
    )


@flow(name="nightly-load")
def nightly_load():
    parent = post_start()
    run_dbt_build()
    post_finished(parent)
