# Incremental candidates

## A full-rebuild table is a candidate when all of these hold

1. **It costs something.** A full rebuild scans a lot of data, multiplied by how often it runs. A small table rebuilt daily isn't worth incremental complexity: say so and move on.
2. **Its upstream is temporal.** Rows arrive over time and old rows rarely change. Judge it by how the source is synced:

| Upstream sync | How to tell | Incremental-friendly? |
|---|---|---|
| Event streams / logs (Kafka, Pub/Sub, Segment, Snowplow, GA4) | Event or publish timestamp, append-only | Yes. Immutable rows: filter on event or load time. |
| ELT append (Fivetran history mode, Airbyte *append*, dlt `append`) | Connector config, `_airbyte_extracted_at`, `_dlt_load_id` | Yes, on the load timestamp |
| ELT merge/upsert (Fivetran default, Airbyte *append+dedup*, dlt `merge`) | `_fivetran_synced`, `updated_at`, dlt `merge` | Yes, but rows mutate in place. Merge on the key, filtered on `updated_at` or the load timestamp. Watch for soft deletes (`_fivetran_deleted`). |
| Full replace (Airbyte *overwrite*, dlt `replace`, nightly dumps) | The table is truncated each load | **No.** There's no watermark unless a trustworthy `updated_at` column exists. Hard deletes are invisible to an incremental. |
| CDC (Debezium, Datastream, Fivetran HVR) | `op` / `_change_type` columns | Yes. Apply changes with merge, deletes included. |
| Files in object storage / external tables | Path or file name per period | Only if filtered on file path or period. Otherwise every read scans every file. |
| Seeds, small dimensions | n/a | No |

   To find the sync mode, look at:
   - source YAML `loaded_at_field` / freshness config (it names the load timestamp)
   - loader metadata columns
   - ingestion code in the repo (dlt `write_disposition`, Airbyte/Fivetran config)
   - orchestration YAML

   If the sync mode can't be determined, say so and list it as the question to answer before converting.

3. **Its grain is stable.** There's a deterministic unique key, and a row's value doesn't depend on rows outside the lookback window.

## Blockers: report "not a candidate because…"

- **Window functions over full history per key** (`row_number`, `lag`, `first_value`, running totals with no date bound). These need the whole history, unless they can be restricted to the keys touched in the window.
- **Aggregations to an all-time grain** (lifetime value, first seen). Merge on the key and recompute only the touched keys, or leave it as a table.
- **Joins to slowly changing dimensions**, where a dimension change should restate old facts.
- **Hard deletes upstream** that downstream must reflect.

## Strategy

The adapter file lists which strategies exist and how they behave on that warehouse.

- **Immutable events with a date column**: replace whole date partitions (`insert_overwrite` on BigQuery/Databricks with partitions, `delete+insert` or `microbatch` elsewhere), or `append` if duplicates are impossible.
- **Mutable rows keyed by id**: `merge` on the unique key, filtered on `updated_at` or the load timestamp. Add `incremental_predicates` so the merge scans only recent target rows.
- **Large backfills or time-sliced reprocessing**: `microbatch` (dbt ≥ 1.9) with `event_time`, `batch_size` and `lookback`.

Converting needs a **full refresh** once. Put that in the risk column.

## Health of existing incrementals

Compare the data scanned per incremental run (query history) with the table size:

- **Scan per run ≈ table size**: it isn't pruning. Common causes:
  - The filter is on a derived expression the warehouse can't prune (`cast(ts as date)` when the table is partitioned or clustered on `ts`).
  - The filter is applied after a join.
  - Only one side of a join is filtered.
  - A `select max(ts) from {{ this }}` subquery that the warehouse won't prune on (BigQuery in particular). Prefer a literal or `current_date - N`.
  - A window or `qualify` over the unfiltered input.
- **Lookback too wide**: measure actual late arrival, `max(load_time - event_time)` over the last 90 days, and propose p99 plus a margin.
- **Merge without predicates** on a large target: every run scans the whole target. Add `incremental_predicates`.
- **Expensive full-rebuild upstream of an incremental**: the saving is upstream, so report it there.
