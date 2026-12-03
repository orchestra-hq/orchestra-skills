"""Prefect block holding an Entra app's client secret for ADLS access."""
from prefect import flow, task
from prefect.blocks.system import Secret
from prefect_azure import AzureBlobStorageCredentials
from azure.identity import ClientSecretCredential
from azure.storage.blob import BlobServiceClient

ACCOUNT_URL = "https://acmeanalytics.blob.core.windows.net"


@task
def upload_orders() -> None:
    tenant_id = Secret.load("azure-tenant-id").get()
    client_id = Secret.load("azure-client-id").get()
    client_secret = Secret.load("azure-client-secret").get()
    credential = ClientSecretCredential(tenant_id, client_id, client_secret)
    client = BlobServiceClient(ACCOUNT_URL, credential=credential)
    client.get_container_client("exports").upload_blob(
        "orders.csv", b"id,total\n", overwrite=True
    )


@flow
def export_orders() -> None:
    upload_orders()
