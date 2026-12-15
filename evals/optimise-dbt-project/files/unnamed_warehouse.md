# Repository excerpt: `telemetry`

`profiles.yml`
```yaml
telemetry:
  target: prod
  outputs:
    prod:
      type: databricks
      catalog: main
      schema: telemetry
      host: dbc-7f1e.cloud.databricks.com
      http_path: /sql/1.0/warehouses/4b9c1d
```

`models/marts/device_metrics_hourly.sql`
```sql
{{ config(materialized='incremental', incremental_strategy='merge', unique_key='metric_pk',
          partition_by=['device_id']) }}
select ...
from {{ ref('stg_device_metrics') }}
{% if is_incremental() %} where metric_hour >= current_timestamp() - interval 2 days {% endif %}
```

## `describe detail main.telemetry.device_metrics_hourly`

| sizeInBytes | numFiles | partitionColumns | clusteringColumns |
|---|---|---|---|
| 412 GB | 2,310,000 | [device_id] | [] |

`select count(distinct device_id)` = 251,000

## How the table is read (compiled SQL of its 3 children, and dashboard queries)

- `where metric_hour >= current_timestamp() - interval 7 days`, grouped by `site_id`
- `where site_id = ? and metric_hour between ? and ?`
- joined to `dim_devices` on `device_id`, with `where metric_hour >= current_date() - 30`
