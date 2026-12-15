# Physical layout from access patterns

Many tables in a dbt project exist only to feed other models in the project. Lay each one out for how its **readers** query it, not for how it's built. The levers differ per warehouse, so take the lever names and limits from the adapter file.

## 1. Find how the table is read

For each expensive or large table:

1. **Readers**: `child_map` in the manifest gives the dbt children. Query history gives everyone else: BI tools, notebooks, reverse ETL. When dbt readers dominate the scan, optimise for them. When a BI tool dominates, optimise for its queries.
2. **Pruning**: compare data scanned per read with the table size. If reads ≈ table size, readers aren't pruning.
3. **Predicates**: read each child's compiled SQL and tally the columns of this table used in:
   - `where` filters, especially date ranges and `is_incremental()` filters
   - `join … on` keys
   - `partition by`, `qualify` and `group by`

   For non-dbt readers, sample their query text from history.

## 2. Decide

Use the tally:

- **Most common range filter (usually a date)**: this is the partition column (BigQuery, Databricks on very large tables), the leading sort key (Redshift), or the leading clustering key (Snowflake, Databricks liquid). Layout on a column nobody filters on prunes nothing.
- **Most common equality or join keys**: the clustering keys after the date (BigQuery `cluster_by`, Databricks `liquid_clustered_by`, Snowflake `cluster_by` on large tables only) or the dist key (Redshift).
- **Over-partitioning**: many tiny partitions cost more than they save. Each adapter file gives the size guidance. The usual fix is coarser granularity, or clustering only.
- **Existing layout on columns no reader uses**: flag it. It costs maintenance and helps nobody.
- **Guard rails**:
  - A required partition filter (BigQuery `require_partition_filter`) stops accidental full scans. Check that non-dbt readers always filter first, because it breaks unfiltered dashboards.
  - Partition expiry or retention, for tables used only as a rolling window.

**Incremental targets**: the partition or cluster column must match the incremental filter column, or the overwrite or merge scans or replaces the wrong data.

## 3. Materialisation fit

- **View or ephemeral model with several expensive children**: each child re-executes it. Make it a table, or incremental.
- **Table with exactly one child, rebuilt every run, read by nothing else**: candidate for view or ephemeral. That saves a write and storage, but only if the child reads it once.
- **Heavy aggregate queried constantly by BI**: a pre-aggregated model, or a warehouse materialized view / dynamic table. Note that this moves cost out of the dbt build.
- **Chains of views** (view → view → view) feeding expensive models: the whole chain is recompiled into every reader.

## Changing layout

Whether a change applies in place or needs a **full refresh** depends on the warehouse; the adapter file says which. Always state it in the risk column. Check whether the source still holds full history before full-refreshing an incremental model, and never full-refresh a model configured `full_refresh: false`.
