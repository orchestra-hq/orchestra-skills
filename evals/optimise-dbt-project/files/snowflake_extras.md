# Project snapshot: `marketing` (dbt-snowflake 1.9)

All models run on warehouse `DBT_XL` (X-Large, 16 credits/hour). The Orchestra pipeline runs `dbt build` every 15 minutes (96 builds/day).

Sources: `raw.web.pageviews` (append-only, 210 columns) and `raw.ads.spend` are both loaded by one nightly Fivetran sync at 01:00 (freshness `loaded_at_field: _fivetran_synced`). Nothing else writes to them.

## Query history, last 30 days (2,880 builds)

| node_id | materialized | credits | p95_s |
|---|---|---|---|
| model.marketing.int_touchpoints | view | 0.4 | 1 |
| model.marketing.attribution_first_touch | table | 150 | 38 |
| model.marketing.attribution_last_touch | table | 148 | 37 |
| model.marketing.attribution_linear | table | 162 | 41 |
| model.marketing.attribution_daily | table | 120 | 31 |
| model.marketing.campaign_touch_summary | table | 60 | 16 |
| model.marketing.spend_by_channel | table | 29 | 2 |
| model.marketing.legacy_channel_map | table | 31 | 2 |
| (no node_id: introspection and source freshness) | — | 52 | 4 |

## Models

`int_touchpoints` (view) does `select * from raw.web.pageviews` (210 columns), then unnests and regex-parses the UTM parameters. The manifest `child_map` for it lists `attribution_first_touch`, `attribution_last_touch`, `attribution_linear`, `attribution_daily` and `campaign_touch_summary`. Between them, their compiled SQL references these `int_touchpoints` columns: `session_id, user_id, page_url, utm_source, utm_medium, utm_campaign, touch_ts, touch_date`. In each child's query profile, the operators from the `int_touchpoints` view account for 83–87% of execution time.

`spend_by_channel` reads only `raw.ads.spend` (40k rows).

`legacy_channel_map`: `child_map` is empty and there are no exposures. `access_history` over 90 days shows reads only by `DBT_SVC`, all of them dbt's own build and test queries.

`attribution_daily` (table) ends with:
```sql
select *, datediff(day, touch_date, current_date()) as days_ago from final
```
The BI tool runs ~3,000 identical dashboard queries a day against it. The result-cache hit rate is 4%.
