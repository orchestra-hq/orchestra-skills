"""Dagster resource holding an Entra app's client secret for ADLS access."""
from dagster import ConfigurableResource, Definitions, EnvVar, asset
from azure.identity import ClientSecretCredential
from azure.storage.blob import BlobServiceClient


class AzureBlobResource(ConfigurableResource):
    tenant_id: str
    client_id: str
    client_secret: str
    account_url: str

    def client(self) -> BlobServiceClient:
        credential = ClientSecretCredential(
            tenant_id=self.tenant_id,
            client_id=self.client_id,
            client_secret=self.client_secret,
        )
        return BlobServiceClient(self.account_url, credential=credential)


@asset
def exported_orders(azure_blob: AzureBlobResource) -> None:
    container = azure_blob.client().get_container_client("exports")
    container.upload_blob("orders.csv", b"id,total\n", overwrite=True)


defs = Definitions(
    assets=[exported_orders],
    resources={
        "azure_blob": AzureBlobResource(
            tenant_id=EnvVar("AZURE_TENANT_ID"),
            client_id=EnvVar("AZURE_CLIENT_ID"),
            client_secret=EnvVar("AZURE_CLIENT_SECRET"),
            account_url="https://acmeanalytics.blob.core.windows.net",
        )
    },
)
