# Project snapshot: `finance` (dbt-snowflake 1.8)

No query history or warehouse access is available. Only the repository.

`dbt_project.yml`
```yaml
models:
  finance:
    staging: {+materialized: view}
    marts: {+materialized: table}
```

`models/staging/stg_ledger_entries.sql` (view)
```sql
select * from {{ source('erp', 'ledger_entries') }}   -- source has 140 columns; marts use 9
```

`models/staging/stg_fx_rates.sql` (view)
```sql
select currency, rate_date, rate from {{ source('erp', 'fx_rates') }}
```

Six mart models each `ref('stg_ledger_entries')` and join `stg_fx_rates` on `currency` and `entry_date = rate_date`:
`gl_monthly`, `gl_by_entity`, `ap_aging`, `ar_aging`, `cash_position`, `pnl_daily`.

`models/marts/pnl_daily.sql`
```sql
select entry_date, entity_id, account_id, sum(amount * rate) as amount_usd,
       current_timestamp() as refreshed_at
from {{ ref('stg_ledger_entries') }} l
join {{ ref('stg_fx_rates') }} fx on l.currency = fx.currency and l.entry_date = fx.rate_date
group by 1, 2, 3
```

`models/sources.yml`: `erp.ledger_entries` has `loaded_at_field: _fivetran_synced` and is synced by Fivetran once a day at 02:00.

`orchestra/pipeline.yml`: the dbt task runs `dbt build` every 15 minutes.
