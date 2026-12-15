# Snowflake

**Cost unit:** credits, i.e. warehouse uptime × size. A query's elapsed time on a warehouse of a given size is the proxy. `QUERY_ATTRIBUTION_HISTORY` gives credits per query where it's available. `ACCOUNT_USAGE` views lag by up to ~45 minutes.

## Cost per dbt node

```sql
select
  regexp_substr(q.query_text, '"node_id":\\s*"([^"]+)"', 1, 1, 'e') as node_id,
  count(*) as runs,
  round(sum(coalesce(a.credits_attributed_compute, 0)), 2) as credits,
  round(sum(q.total_elapsed_time) / 1000 / 3600, 2) as elapsed_hours,
  round(sum(q.bytes_scanned) / power(1024, 3), 1) as gib_scanned,
  round(sum(q.partitions_scanned) / nullif(sum(q.partitions_total), 0), 2) as scan_ratio,
  round(percentile_cont(0.95) within group (order by q.total_elapsed_time) / 1000, 1) as p95_s,
  any_value(q.warehouse_size) as warehouse_size
from snowflake.account_usage.query_history q
left join snowflake.account_usage.query_attribution_history a using (query_id)
where q.start_time >= dateadd(day, -30, current_timestamp())
  and q.query_text ilike '%"app": "dbt"%'
  and q.execution_status = 'SUCCESS'
group by 1
order by credits desc, elapsed_hours desc
limit 30;
```

- dbt-snowflake also supports a per-model `query_tag`. Use `query_tag` if the project sets it.
- **`scan_ratio`** is micro-partitions scanned ÷ total. A ratio near 1 on a large table means no pruning. It's the Snowflake equivalent of "bytes per read ≈ table size".

## Size and layout

```sql
select table_schema, table_name, row_count,
       round(bytes / power(1024, 3), 2) as gib, clustering_key, is_transient
from <db>.information_schema.tables
where table_type = 'BASE TABLE' order by bytes desc limit 30;

select system$clustering_information('<db>.<schema>.<table>', '(<col>)');  -- depth and overlap
```

## Readers of a table

On Enterprise edition and above, `snowflake.account_usage.access_history` lists the objects each query read. Flatten `base_objects_accessed`, join to `query_history` on `query_id`, and group by `node_id` / `user_name`.

## Layout levers

- **No `partition_by`.** Snowflake micro-partitions automatically, in load order. Never recommend partitioning.
- **Natural clustering**: tables loaded or rebuilt in date order already prune well on date. For full-rebuild tables, an `order by <date_col>` at the end of the model is a free way to get clustering.
- **`cluster_by`**: only for large tables (roughly ≥1 TB, or many thousands of micro-partitions) that are queried selectively on columns that don't follow load order.
  - Automatic Clustering costs credits continuously, so weigh the re-clustering cost against the pruning saving.
  - On small tables, recommend against it.
  - `automatic_clustering: true` in dbt-snowflake enables it.
- **Search Optimization**: for selective point lookups (equality on high-cardinality columns) on large tables. It has a storage and maintenance cost.
- **`transient: true`** (dbt-snowflake's default): no Fail-safe storage. Keep it for rebuildable models.
- **Per-model `snowflake_warehouse`**: right-size compute. Most models fit XS/S. Send only the heavy few to large warehouses. An oversized warehouse for small models wastes credits, because billing is per second of uptime with a 60 s minimum.
- **Dynamic tables / materialized views**: for BI-heavy aggregates. This moves cost out of the dbt build.

**Applying changes:** dbt applies `cluster_by` on create, and table models rebuild with it. For incremental models, enabling clustering doesn't need a full refresh, but the initial re-cluster costs credits.

## Incremental strategies

- **`merge`** (default): add `incremental_predicates` to limit the target scan.
- **`delete+insert`**: often cheaper than merge for replacing a date range.
- **`append`**: immutable, duplicate-free data only.
- **`microbatch`**: time-sliced.
- **`insert_overwrite` on Snowflake replaces the whole table**, not partitions. Never recommend it as a partition-replace strategy here.

## Test notes

Tests run on the model's warehouse. Point expensive tests at a right-sized warehouse, and remember a warehouse resumed only for tests is billed at least 60 s.
