# Project snapshot: `growth` (dbt-bigquery 1.9, on-demand pricing)

## Models (compiled SQL, refs resolved)

`models/marts/revenue_by_customer.sql` (table)
```sql
with latest_orders as (
    select *
    from `proj.staging.stg_orders`
    qualify row_number() over (partition by order_id order by _loaded_at desc) = 1
),
customer_totals as (
    select customer_id, sum(amount) as revenue, count(*) as orders,
           min(order_date) as first_order_date
    from latest_orders
    where status != 'cancelled'
    group by customer_id
)
select c.customer_id, c.country, t.revenue, t.orders
from `proj.staging.stg_customers` c
left join customer_totals t using (customer_id)
```

`models/marts/customer_ltv_segments.sql` (table)
```sql
with latest_orders as (
    select *
    from `proj.staging.stg_orders`
    qualify row_number() over (partition by order_id order by _loaded_at desc) = 1
),
customer_totals as (
    select customer_id, sum(amount) as revenue, count(*) as orders,
           min(order_date) as first_order_date
    from latest_orders
    where status != 'cancelled'
    group by customer_id
)
select customer_id,
       case when revenue > 1000 then 'high' when revenue > 100 then 'mid' else 'low' end as ltv_segment
from customer_totals
```

`models/marts/cohort_retention.sql` (table)
```sql
with latest_orders as (
    select *
    from `proj.staging.stg_orders`
    qualify row_number() over (partition by order_id order by _loaded_at desc) = 1
),
firsts as (
    select customer_id, min(order_date) as first_order_date
    from latest_orders
    where status != 'cancelled'
    group by customer_id
)
select date_trunc(f.first_order_date, month) as cohort_month,
       date_diff(o.order_date, f.first_order_date, month) as months_since_first,
       count(distinct o.customer_id) as active_customers
from latest_orders o
join firsts f using (customer_id)
group by 1, 2
```

All three also format the country label with the same expression:
`initcap(trim(country))`.

`stg_orders` is a **view** over the raw `orders` table (2.4 B rows, 610 GiB; 140 GiB in the columns read).

## Query history, last 30 days

| node_id | runs | gib_billed | slot_hours |
|---|---|---|---|
| model.growth.revenue_by_customer | 30 | 4,210 | 96 |
| model.growth.customer_ltv_segments | 30 | 4,190 | 94 |
| model.growth.cohort_retention | 30 | 4,240 | 121 |
