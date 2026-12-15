# Project snapshot: `logistics` (dbt-redshift 1.9, provisioned ra3.4xlarge × 4)

## Models

`fct_shipments` (incremental, delete+insert on `shipment_date`, 7-day lookback). No `dist` or `sort` config.

Its dbt children (compiled SQL, relevant parts):

`agg_daily_carrier_performance`
```sql
from fct_shipments s
join dim_carriers c on s.carrier_id = c.carrier_id
where s.shipment_date >= dateadd(day, -90, current_date)
```

`agg_customer_shipments`
```sql
from fct_shipments s
join dim_customers cu on s.customer_id = cu.customer_id
where s.shipment_date >= dateadd(day, -30, current_date)
```

`customer_sla_breaches`
```sql
from fct_shipments s
join dim_customers cu on s.customer_id = cu.customer_id
where s.shipment_date >= dateadd(day, -30, current_date) and s.delivered_late
```

`shipment_events_enriched`
```sql
from fct_shipments s
join fct_tracking_events e on s.shipment_id = e.shipment_id
where s.shipment_date >= dateadd(day, -14, current_date)
```

The BI tool (Looker, user `looker_svc`) reads `fct_shipments` with `where shipment_date between …`, grouped by customer.

## svv_table_info

| table | tbl_rows | size_mb | diststyle | sortkey1 | skew_rows | unsorted |
|---|---|---|---|---|---|---|
| fct_shipments | 1,900,000,000 | 410,000 | EVEN | — | 1.0 | — |
| fct_tracking_events | 6,200,000,000 | 1,020,000 | KEY(event_id) | event_ts | 1.1 | 3 |
| dim_customers | 2,100,000 | 900 | EVEN | — | 1.0 | — |
| dim_carriers | 340 | 5 | EVEN | — | 1.0 | — |

## Query history, last 30 days

| node / reader | runs | elapsed_hours | queue_hours | gib_scanned |
|---|---|---|---|---|
| model.logistics.agg_customer_shipments | 30 | 22.0 | 6.1 | 11,900 |
| model.logistics.customer_sla_breaches | 30 | 19.5 | 5.8 | 11,800 |
| model.logistics.agg_daily_carrier_performance | 30 | 14.2 | 4.0 | 11,700 |
| model.logistics.shipment_events_enriched | 30 | 31.0 | 7.7 | 29,500 |
| looker_svc (reads of fct_shipments) | 4,100 | 88.0 | 21.0 | 640,000 |
