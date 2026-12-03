"""Dagster op that authenticates to Azure with DefaultAzureCredential."""
import io

import pandas as pd
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient
from dagster import op

ACCOUNT_URL = "https://acmeanalytics.blob.core.windows.net"


@op
def publish_daily_margin() -> None:
    credential = DefaultAzureCredential()
    client = BlobServiceClient(ACCOUNT_URL, credential=credential)
    frame = pd.DataFrame({"sku": ["a-1", "b-2"], "margin": [0.31, 0.22]})
    buffer = io.StringIO()
    frame.to_csv(buffer, index=False)
    client.get_container_client("reports").upload_blob(
        "daily_margin.csv", buffer.getvalue(), overwrite=True
    )
