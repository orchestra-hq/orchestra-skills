# BigQuery

**Cost unit:** on-demand billing charges for bytes billed. Editions/reservations charge for slot time. Find out which the project uses, and rank by that unit.

## Cost per dbt node

```sql
select
  regexp_extract(query, r'"node_id":\s*"([^"]+)"') as node_id,
  count(*) as runs,
  round(sum(total_bytes_billed) / pow(1024, 3), 2) as gib_billed,
  round(sum(total_slot_ms) / 1000 / 3600, 2) as slot_hours,
  round(approx_quantiles(timestamp_diff(end_time, start_time, millisecond), 100)[offset(95)] / 1000, 1) as p95_s
from `region-<region>`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
where creation_time >= timestamp_sub(current_timestamp(), interval 30 day)
  and job_type = 'QUERY' and state = 'DONE'
  and regexp_contains(query, r'"app":\s*"dbt"')
group by 1
order by slot_hours desc
limit 30
```

- Use the profile's `location` for `<region>`.
- With `query-comment: {job-label: true}` in `dbt_project.yml`, the node is also in `labels`.
- Exclude CI targets by `destination_table.dataset_id` or by `"target_name"` in the comment.

## Size and layout

```sql
select table_schema, table_name, total_rows,
       round(total_logical_bytes / pow(1024, 3), 2) as gib
from `region-<region>`.INFORMATION_SCHEMA.TABLE_STORAGE
where not deleted order by total_logical_bytes desc limit 30;

select table_name, count(*) as partitions,
       round(avg(total_logical_bytes) / pow(1024, 2), 1) as avg_partition_mib
from `<dataset>`.INFORMATION_SCHEMA.PARTITIONS
where partition_id not in ('__NULL__', '__UNPARTITIONED__')
group by 1 order by partitions desc;
```

## Readers of a table

```sql
select coalesce(regexp_extract(query, r'"node_id":\s*"([^"]+)"'), user_email) as reader,
       count(*) as reads, round(sum(total_bytes_billed) / pow(1024, 3), 2) as gib_billed
from `region-<region>`.INFORMATION_SCHEMA.JOBS_BY_PROJECT, unnest(referenced_tables) rt
where creation_time >= timestamp_sub(current_timestamp(), interval 30 day)
  and rt.dataset_id = '<dataset>' and rt.table_id = '<table>'
group by 1 order by gib_billed desc;
```

If GiB per read ≈ table size, readers aren't pruning.

## Layout levers

- **`partition_by`**: one date, timestamp or integer-range column.
  - Aim for partitions of roughly ≥1 GiB. A table of a few GiB with daily partitions (a few MiB each) is over-partitioned. Use `granularity: month`, or skip partitioning and cluster instead.
  - Limit: 10,000 partitions per table.
- **`cluster_by`**: up to 4 columns, most-filtered first. Helps at any size, and re-clustering is free and automatic. Often the right answer when partitions would be too small.
- **`require_partition_filter: true`**: blocks full scans. Breaks readers that don't filter.
- **`partition_expiration_days`**: for rolling-window tables.
- **Wildcard tables (`events_*`)**: always filter on `_TABLE_SUFFIX`.

**Applying changes:**
- Table models pick up new partitioning or clustering on the next build.
- Incremental models need a **full refresh** to change `partition_by`.
- Clustering changes on incremental models apply to newly written data, and BigQuery re-clusters in the background.

## Incremental strategies

- **`merge`** (default): scans the whole target unless you add `incremental_predicates` or partition pruning.
- **`insert_overwrite`**: replaces whole partitions, so there's no target scan for the merge. Best for immutable date-partitioned events. Add `copy_partitions: true` for free partition swaps.
- **`microbatch`**: time-sliced, uses `event_time`.
- Don't filter with `max(ts) from {{ this }}` in a subquery, because BigQuery doesn't prune on it. Use `date_sub(current_date(), interval N day)`.

## Test notes

Every test is a billed query. A `where` partition filter on large-table tests matters more here than anywhere else under on-demand pricing.
