from dagster import Definitions, OpExecutionContext, job, op
from dagster_slack import SlackResource


@op
def post_start(context: OpExecutionContext, slack: SlackResource) -> dict:
    # Parent message. The ts is returned so the later op can reply under it.
    resp = slack.get_client().chat_postMessage(
        channel="#data-team",
        text="Nightly load started.",
    )
    return {"channel": resp["channel"], "ts": resp["ts"]}


@op
def run_dbt_build(context: OpExecutionContext, parent: dict) -> dict:
    ...
    return parent


@op
def post_finished(context: OpExecutionContext, slack: SlackResource, parent: dict) -> None:
    # Reply in the parent's thread, not a new top-level message.
    slack.get_client().chat_postMessage(
        channel=parent["channel"],
        thread_ts=parent["ts"],
        text="Nightly load finished.",
    )


@job
def nightly_load():
    post_finished(run_dbt_build(post_start()))


defs = Definitions(jobs=[nightly_load], resources={"slack": SlackResource(token="...")})
