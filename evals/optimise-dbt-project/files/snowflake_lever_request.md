# Repository excerpt: `web_analytics` (dbt-snowflake 1.9)

`models/marts/fct_page_views.sql`
```sql
{{ config(materialized='table') }}
select page_view_id, session_id, user_id, page_path, viewed_at, viewed_at::date as view_date
from {{ ref('stg_page_views') }}
```

`information_schema.tables`: `fct_page_views` has 61,000,000 rows, 3.2 GB, clustering_key NULL.

Downstream models read it with `where view_date >= dateadd(day, -28, current_date())`.

No query history has been shared.
