# Project snapshot: `iot_platform` (dbt-databricks 1.9, Unity Catalog, serverless SQL warehouse)

## models/marts/schema.yml (excerpt)

```yaml
models:
  - name: fct_readings            # incremental, merge on reading_id, 3-day lookback on reading_date
    config:
      partition_by: [device_id]   # ~180,000 distinct devices
    columns:
      - name: reading_id
        data_tests: [unique, not_null]
      - name: device_id
        data_tests:
          - relationships:
              arguments: {to: ref('dim_devices'), field: device_id}
    data_tests:
      - dbt_utils.unique_combination_of_columns:
          arguments:
            combination_of_columns: [device_id, sensor_id, reading_ts, metric]
  - name: dim_devices             # table, 180k rows
```

## tests/assert_no_orphan_alerts.sql

```sql
select *
from {{ ref('fct_alerts') }}
where reading_id not in (select reading_id from {{ ref('fct_readings') }})
```

## Table detail

| table | rows | size | numFiles | partitionColumns | clusteringColumns |
|---|---|---|---|---|---|
| fct_readings | 9.6 B | 1.1 TB | 1,412,000 | device_id | — |
| fct_alerts | 3.1 M | 0.4 GB | 9 | — | — |

## Query history, last 30 days (system.query.history)

| node_id | runs | hours | gib_read |
|---|---|---|---|
| model.iot_platform.fct_readings | 60 | 4.1 | 2,300 |
| test.iot_platform.dbt_utils_unique_combination_of_columns_fct_readings_... | 60 | 19.8 | 61,000 |
| test.iot_platform.relationships_fct_readings_device_id__device_id__ref_dim_devices_ | 60 | 11.2 | 22,400 |
| test.iot_platform.assert_no_orphan_alerts | 60 | 9.7 | 21,900 |
| test.iot_platform.unique_fct_readings_reading_id | 60 | 7.9 | 20,100 |
