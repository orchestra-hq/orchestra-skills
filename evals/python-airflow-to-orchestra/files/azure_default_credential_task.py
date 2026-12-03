"""Airflow PythonOperator that authenticates to Azure with DefaultAzureCredential."""
import io
from datetime import datetime

import pandas as pd
from airflow import DAG
from airflow.operators.python import PythonOperator
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient

ACCOUNT_URL = "https://acmeanalytics.blob.core.windows.net"


def publish_daily_margin() -> None:
    credential = DefaultAzureCredential()
    client = BlobServiceClient(ACCOUNT_URL, credential=credential)
    frame = pd.DataFrame({"sku": ["a-1", "b-2"], "margin": [0.31, 0.22]})
    buffer = io.StringIO()
    frame.to_csv(buffer, index=False)
    client.get_container_client("reports").upload_blob(
        "daily_margin.csv", buffer.getvalue(), overwrite=True
    )


with DAG(
    dag_id="daily_margin",
    start_date=datetime(2024, 1, 1),
    schedule="0 7 * * *",
    catchup=False,
) as dag:
    PythonOperator(task_id="publish_daily_margin", python_callable=publish_daily_margin)
