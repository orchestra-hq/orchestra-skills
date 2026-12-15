# Project snapshot: `subscriptions` (dbt-bigquery 1.9, on-demand pricing)

`models/marts/subscription_daily.sql` (table)
```sql
with spine as (
    select day
    from unnest(generate_date_array('2015-01-01', current_date())) as day
),
subs as (
    select s.subscription_id, s.account_id, s.started_on, s.ended_on, s.plan
    from {{ ref('subscriptions') }} s
)
select distinct
    spine.day,
    subs.subscription_id,
    subs.account_id,
    subs.plan
from spine
cross join subs
left join {{ ref('invoices') }} i on i.account_id = subs.account_id
where spine.day between subs.started_on and coalesce(subs.ended_on, current_date())
```

## Table stats

| table | rows | notes |
|---|---|---|
| subscriptions | 220,412 | `min(started_on)` = 2021-03-01; `count(distinct subscription_id)` = 220,412 |
| invoices | 9,104,880 | `count(distinct account_id)` = 227,300 |
| subscription_daily | 61,020,551 | |

## Query plan of the last run (stage summary)

| stage | records read | records written |
|---|---|---|
| S00: Input (subscriptions) | 220,412 | 220,412 |
| S01: Input (invoices) | 9,104,880 | 9,104,880 |
| S02: Join+ (cross, spine) | 220,412 | 931,000,000 |
| S03: Join+ (invoices) | 931,000,000 | 2,412,000,000 |
| S04: Aggregate (distinct) | 2,412,000,000 | 61,020,551 |

## Query history, last 30 days

`model.subscriptions.subscription_daily`: 30 runs, 1,050 slot-hours, 210 GiB billed. It's the project's most expensive model.
