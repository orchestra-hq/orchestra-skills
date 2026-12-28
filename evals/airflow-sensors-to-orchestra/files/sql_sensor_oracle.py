from datetime import datetime

from airflow import DAG
from airflow.providers.oracle.operators.oracle import OracleOperator
from airflow.sensors.sql import SqlSensor

with DAG(
    dag_id="oracle_orders_handoff",
    schedule_interval="0 7 * * *",
    start_date=datetime(2024, 1, 1),
    catchup=False,
) as dag:
    # The ERP writes today's orders some time between 06:00 and 07:30.
    wait_for_orders = SqlSensor(
        task_id="wait_for_orders",
        conn_id="oracle_prod",
        sql=(
            "SELECT order_id FROM erp.orders "
            "WHERE load_date >= TRUNC(SYSDATE) FETCH FIRST 1 ROW ONLY"
        ),
        poke_interval=120,
        timeout=5400,  # 90 minutes
        mode="reschedule",
    )

    stage_orders = OracleOperator(
        task_id="stage_orders",
        oracle_conn_id="oracle_prod",
        sql="INSERT INTO staging.orders SELECT * FROM erp.orders WHERE load_date >= TRUNC(SYSDATE)",
    )

    wait_for_orders >> stage_orders
