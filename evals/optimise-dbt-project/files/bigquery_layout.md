# Project snapshot: `product` (dbt-bigquery 1.9, on-demand pricing)

## models/clean/activity_events.sql (config)

```sql
{{ config(
    materialized='incremental',
    incremental_strategy='insert_overwrite',
    partition_by={'field': 'event_date', 'data_type': 'date', 'granularity': 'day'},
    cluster_by=['event_id']
) }}
```

## INFORMATION_SCHEMA

TABLE_STORAGE: `activity_events` has 12,400,000 rows, total_logical_bytes 6,400,000,000.

PARTITIONS (summary): 760 partitions, from `20241115` to `20261214`. avg total_logical_bytes per partition 8,420,000.

## Children: compiled SQL (FROM/WHERE/JOIN only)

`events_enriched`
```sql
from `proj.clean.activity_events` e
left join `proj.intermediate.account_org_map` m on e.account_id = m.account_id
```

`usage_by_org_daily`
```sql
from `proj.clean.activity_events`
where organisation_id is not null
group by organisation_id, event_date
```

`signup_attribution`
```sql
from `proj.clean.activity_events`
where event_name = 'signup'
qualify row_number() over (partition by organisation_id order by publish_time) = 1
```

`account_org_map`
```sql
select distinct account_id, organisation_id
from `proj.clean.activity_events`
```

`session_paths`
```sql
from `proj.clean.activity_events`
where event_date >= date_sub(current_date(), interval 3 day)
qualify lag(event_name) over (partition by session_id order by publish_time) is distinct from event_name
```

## JOBS_BY_PROJECT: readers of activity_events, last 30 days

| reader | reads | gib_billed |
|---|---|---|
| model.product.events_enriched | 300 | 1,740 |
| model.product.signup_attribution | 300 | 420 |
| model.product.account_org_map | 300 | 330 |
| model.product.usage_by_org_daily | 300 | 1,620 |
| model.product.session_paths | 300 | 6 |
| bi-tool@proj.iam.gserviceaccount.com | 1,400 | 1,650 |

## Five sampled BI queries (WHERE clauses)

```sql
where organisation_id = 'org_8f2' and event_date between '2026-11-01' and '2026-11-30'
where organisation_id = 'org_133'
where organisation_id in ('org_8f2', 'org_77a') and event_date >= '2026-12-01'
where event_name = 'report_viewed' and event_date >= '2026-12-08'
where organisation_id = 'org_501' and event_name = 'export_started'
```
