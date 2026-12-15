# Project snapshot: `shop_analytics` (dbt-snowflake 1.9)

## models/sources.yml

```yaml
sources:
  - name: segment
    schema: segment_prod
    config:
      loaded_at_field: received_at
    tables:
      - name: tracks
  - name: crm
    schema: airbyte_crm
    tables:
      - name: customers
  - name: shop
    schema: fivetran_shop
    config:
      loaded_at_field: _fivetran_synced
    tables:
      - name: orders
```

## ingestion/airbyte/connections/crm.json (excerpt)

```json
{"streams": [{"name": "customers", "syncMode": "full_refresh", "destinationSyncMode": "overwrite"}],
 "schedule": {"units": 6, "timeUnit": "hours"}}
```

## Source columns (information_schema)

- `segment_prod.tracks`: message_id, user_id, event, timestamp, received_at, context_page_url, + 40 context_* columns
- `airbyte_crm.customers`: id, email, plan, country, created_at, _airbyte_extracted_at
- `fivetran_shop.orders`: id, customer_id, amount, status, created_at, updated_at, _fivetran_synced, _fivetran_deleted

## Models (all materialized: table, built hourly by the `hourly` selector)

`fct_events.sql`
```sql
select message_id as event_id, user_id, event as event_name,
       timestamp as event_at, received_at, context_page_url as page_url
from {{ source('segment', 'tracks') }}
```

`dim_customers.sql`
```sql
select id as customer_id, email, plan, country, created_at
from {{ source('crm', 'customers') }}
```

`fct_orders.sql`
```sql
select id as order_id, customer_id, amount, status, created_at, updated_at
from {{ source('shop', 'orders') }}
where not _fivetran_deleted
```

`customer_lifetime.sql`
```sql
select customer_id, min(created_at) as first_order_at,
       sum(amount) as lifetime_revenue, count(*) as lifetime_orders
from {{ ref('fct_orders') }}
group by 1
```

## Query history, last 30 days (warehouse TRANSFORM_L)

| node_id | runs | credits | gib_scanned | partitions_scanned / partitions_total | p95_s |
|---|---|---|---|---|---|
| model.shop_analytics.fct_events | 720 | 412.0 | 51,800 | 1.00 | 118 |
| model.shop_analytics.fct_orders | 720 | 38.5 | 2,950 | 1.00 | 14 |
| model.shop_analytics.customer_lifetime | 720 | 21.0 | 1,400 | 1.00 | 9 |
| model.shop_analytics.dim_customers | 720 | 3.1 | 11 | 1.00 | 2 |

## Ad-hoc query result

```sql
select approx_percentile(datediff(hour, timestamp, received_at), 0.99) from segment_prod.tracks
where received_at >= dateadd(day, -90, current_date);
-- 47
```
