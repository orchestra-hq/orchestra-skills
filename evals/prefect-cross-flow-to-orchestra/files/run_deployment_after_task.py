from prefect import flow, task
from prefect.deployments import run_deployment


@task
def load_orders():
    ...


@task
def rebuild_marts():
    # Runs for roughly another two hours after load_orders returns.
    ...


@flow
def nightly_elt():
    load_orders()
    # Fire-and-forget: the revenue report only needs the orders load, so it is
    # launched here rather than at the end of the flow.
    run_deployment("revenue-report/prod", timeout=0)
    rebuild_marts()
