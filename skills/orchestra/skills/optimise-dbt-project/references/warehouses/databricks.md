# Databricks

**Cost unit:** DBUs. For dbt on a SQL warehouse, query duration × warehouse size is the per-node proxy. On job or all-purpose clusters, cost is only visible per job (`system.billing.usage`), not per node. Use `run_results.json` timings for nodes there, and the `databricks-cost-drivers` skill for job level.

## Cost per dbt node (SQL warehouses / serverless)

```sql
select
  regexp_extract(statement_text, '"node_id":\\s*"([^"]+)"', 1) as node_id,
  count(*) as runs,
  round(sum(total_duration_ms) / 1000 / 3600, 2) as hours,
  round(sum(read_bytes) / power(1024, 3), 1) as gib_read,
  round(sum(read_files) / count(*), 0) as avg_files_read,
  round(percentile(total_duration_ms, 0.95) / 1000, 1) as p95_s
from system.query.history
where start_time >= current_timestamp() - interval 30 days
  and statement_text like '%"app": "dbt"%'
  and execution_status = 'FINISHED'
group by 1
order by hours desc
limit 30;
```

Pruning signal: compare `pruned_files` and `read_files`. If most files are read, nothing was skipped.

## Size and layout

```sql
describe detail <catalog>.<schema>.<table>;  -- sizeInBytes, numFiles, partitionColumns, clusteringColumns
```

Many small files (`numFiles` high, average file size well under ~128 MB) means `OPTIMIZE` or predictive optimisation isn't keeping up.

## Readers of a table

`system.access.table_lineage` lists who read the table:
- filter on `source_table_full_name`
- group by `entity_type` / `entity_id` (jobs, notebooks, dashboards) and `created_by`

dbt reads show up under the job or warehouse that runs dbt.

## Layout levers

- **Liquid clustering (`liquid_clustered_by`, or `auto_liquid_cluster: true`)**: the default recommendation. Up to 4 keys, can be changed without rewriting the table, and replaces both partitioning and Z-order.
- **`partition_by`**: only for very large tables (roughly ≥1 TB), on a low-cardinality column (usually a date), with partitions of ≥1 GB each. Partitioning a small or mid-size table, or on a high-cardinality column, creates small-file problems. Recommend liquid clustering instead.
- **`zorder`**: legacy. Prefer liquid clustering on new work.
- **Predictive optimisation, or scheduled `OPTIMIZE` / `VACUUM`**: keeps files compacted.
- **Compute**: Photon-enabled, right-sized SQL warehouses. Per-model `databricks_compute` sends heavy models to bigger compute.

**Applying changes:**
- Changing liquid clustering keys applies in place: new writes cluster, and `OPTIMIZE` re-clusters existing data.
- Changing `partition_by` needs a **full refresh**.

## Incremental strategies

- **`merge`** (default): add `incremental_predicates` or `merge_with_schema_evolution` as needed. Merges scan the target unless they're pruned.
- **`replace_where`**: replaces rows matching a predicate (e.g. the last N days). An efficient "replace a window" option.
- **`insert_overwrite`**: dynamic partition overwrite when `partition_by` is set. With no partitions, it overwrites the whole table.
- **`append`**, **`microbatch`**.

## Test notes

Tests run on the dbt compute. Scoping large-table tests with `where` cuts files read. Liquid clustering on the tested key helps `unique` and `relationships`.
