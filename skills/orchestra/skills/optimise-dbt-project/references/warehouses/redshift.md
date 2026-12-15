# Redshift

**Cost unit:** on provisioned clusters, cluster time and contention (queue wait). On Serverless, RPU-seconds. Elapsed time plus data scanned per node is the proxy on both.

## Cost per dbt node

```sql
select
  regexp_substr(h.query_text, '"node_id": "[^"]+"') as node_id,  -- strip the prefix when reporting
  count(*) as runs,
  round(sum(h.elapsed_time) / 1e6 / 3600, 2) as elapsed_hours,
  round(sum(h.queue_time) / 1e6 / 3600, 2) as queue_hours,
  round(sum(d.scanned_mb) / 1024.0, 1) as gib_scanned
from sys_query_history h
left join (
  select query_id, sum(blocks_read) as scanned_mb  -- 1 block = 1 MB
  from sys_query_detail group by 1
) d using (query_id)
where h.start_time >= dateadd(day, -30, getdate())
  and h.query_text like '%"app": "dbt"%'
  and h.status = 'success'
group by 1
order by elapsed_hours desc
limit 30;
```

- `query_text` is truncated to 4,000 characters. dbt's comment comes first, so `node_id` survives.
- On older clusters, use `stl_query.querytxt`.

## Size and layout

```sql
select "schema", "table", tbl_rows, size as size_mb, diststyle, sortkey1,
       skew_rows, unsorted, stats_off
from svv_table_info order by size desc limit 30;
```

- **`skew_rows`** > ~4 means the dist key distributes badly.
- **`unsorted`** > ~20%, or **`stats_off`** > ~10%, means VACUUM or ANALYZE is falling behind (auto vacuum or analyze, or a schedule).

## Readers of a table

`sys_query_detail` has the table scanned per step. Join to `sys_query_history` for the query text (`node_id`) or `user_id`. `stl_scan` + `stl_query` on older clusters.

## Layout levers

dbt-redshift configs: `dist`, `sort`, `sort_type`. **There is no `partition_by` or `cluster_by`.**

- **Dist key (`dist: '<col>'`)**: the join key of the largest, most frequent joins. Co-locating fact and dimension on the same key avoids redistribution. The key needs high cardinality and even distribution (check `skew_rows`).
- **`dist: 'all'`**: small dimensions (up to a few million rows) joined to large facts. Copied to every node, so joins never redistribute.
- **`dist: 'even'` / `'auto'`**: when there's no dominant join.
- **Sort key (`sort: ['<date_col>', …]`)**: lead with the most common range filter, usually the date. A compound sort key is the default. Interleaved keys are rarely worth their vacuum cost.
- **Materialized views with auto refresh**: for BI-heavy aggregates. **Late-binding views** (`bind: false`) avoid rebuild dependencies.
- **WLM / concurrency scaling** (provisioned): heavy dbt models can starve BI queues. Check `queue_hours`.

**Applying changes:**
- Table models pick up dist and sort keys on the next build.
- Incremental models need a **full refresh** through dbt. Redshift can also `ALTER TABLE … ALTER DISTKEY/SORTKEY` in place.

## Incremental strategies

- **`append`** (default)
- **`delete+insert`**: good for replacing a date window.
- **`merge`**, **`microbatch`**
- The target's sort key should match the incremental filter column, so the delete and the filter are range-restricted.

## Test notes

Tests compete for WLM slots with the build. Scoping with `where` on the sort key column makes them range-restricted scans.
