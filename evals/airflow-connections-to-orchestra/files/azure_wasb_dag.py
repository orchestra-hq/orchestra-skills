"""Airflow DAG whose wasb connection holds an Entra app's client secret in `extra`."""
from datetime import datetime

from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.providers.microsoft.azure.hooks.wasb import WasbHook

# Connection `azure_blob_prod` is defined in the Airflow UI as:
#   conn_type: wasb
#   login:     11111111-2222-3333-4444-555555555555        # Entra app client id
#   password:  <client secret value>
#   extra:     {"tenant_id": "99999999-8888-7777-6666-555555555555",
#               "account_url": "https://acmeanalytics.blob.core.windows.net"}


def upload_orders() -> None:
    hook = WasbHook(wasb_conn_id="azure_blob_prod")
    hook.load_string("id,total\n", container_name="exports", blob_name="orders.csv", overwrite=True)


with DAG(
    dag_id="export_orders",
    start_date=datetime(2024, 1, 1),
    schedule="0 6 * * *",
    catchup=False,
) as dag:
    PythonOperator(task_id="upload_orders", python_callable=upload_orders)
