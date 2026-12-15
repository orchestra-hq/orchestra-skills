# Other checks

Quick wins worth a pass on every audit. Each one still needs evidence before it goes in the report.

| Check | How to detect | Fix |
|---|---|---|
| **Build frequency vs. data arrival** | Runs per day per node (query history) vs. how often its sources load (freshness `loaded_at_field`, ingestion schedule) | A model rebuilt 24×/day on a daily source wastes 23 builds. Use `build_after` / source freshness with state-aware orchestration (`configure-dbt-build-after`), or move it to a slower selector. |
| **Unused models** | No dbt children, no exposure, no reads in query history for 30+ days | Disable or delete. Confirm with the user first, since BI explores may read it rarely. |
| **`select *` from wide sources** | `select *` in staging over wide tables, with columns unused downstream | Select only the columns used. Columnar warehouses bill or scan per column. |
| **Fan-out joins** | Output rows ≫ input rows, or `distinct`/dedupe covering for a join | Fix the join grain. The `distinct` pays to shuffle the inflated rows. |
| **Unbounded spines and cross joins** | Date spine × entity over all history | Bound it to the needed range, or make it incremental. |
| **Result-cache misses on BI-facing models** | Low cache-hit rate on tables BI queries repeatedly; `current_timestamp()` / `now()` / `random()` in **views** BI reads | Rebuilding a table invalidates its cached results (BigQuery, Snowflake and Databricks SQL), so needless rebuilds cause misses. Check the size of the effect first: expected misses per day ≈ rebuilds per day × distinct query texts. If that doesn't explain the hit rate, look for varying query text, roles, or caching being disabled. Non-deterministic functions only bust the cache when evaluated at query time (views, or the BI query itself). In a **table** they're computed once per build, so don't flag them as a cache problem. Flag them as staleness instead, if the value must be current. |
| **Sharded or external sources read without a filter** | Wildcard tables (`events_*`) without a suffix filter, external tables read by many nodes | Add the suffix or partition filter, or land them once into a managed table. |
| **Compute sizing per model** (Snowflake warehouse, Databricks SQL warehouse or cluster) | Every model runs on one large warehouse | Snowflake `snowflake_warehouse` per model: small for most, large for a heavy few. Databricks per-model `databricks_compute`. |
| **Untagged dbt overhead** | Large query-history bucket with no `node_id`: introspection, `run-operation`, freshness, docs | Check that metadata queries aren't scanning data (e.g. freshness on a `loaded_at_field` with no partition filter). |
| **CI cost** | Query history for CI targets or schemas | Slim CI (`state:modified+ --defer`), `--empty` for schema-only validation, and cleanup or expiry of PR schemas (`orchestra-dbt-slim-ci-setup`) |
| **Snapshots** | Snapshots of large tables using `check_cols='all'` | Use the `timestamp` strategy on a reliable `updated_at`, and snapshot only the columns that need history. |
| **Seeds used as large tables** | Seeds over ~1 MB, reloaded every build | Load them as a source instead. |
