# dbt Core: warehouse cost and artifacts

Loaded for `DBT_CORE_EXECUTE` tasks (with [dbt-core-orchestra.md](dbt-core-orchestra.md)) and for
dbt Core run outside Orchestra (repo and warehouse only). Billing unit: **warehouse cost**
(Snowflake credits, BigQuery bytes billed or slot-hours, Databricks DBUs) and runtime.

## Prerequisites

- **Orchestra (when it runs the project):** `list_task_runs` and `list_operations` for the
  project's dbt Core tasks give per-node status and duration, and cost per operation when
  Snowflake or BigQuery enrichment is on. `list_task_run_artifacts` and
  `download_task_run_artifact` give `run_results.json` and `manifest.json`.
- **Warehouse read connection** (optional, for cost):
  - Snowflake `ACCOUNT_USAGE.QUERY_HISTORY`, `QUERY_ATTRIBUTION_HISTORY` and `ACCESS_HISTORY`
    (database role `SNOWFLAKE.GOVERNANCE_VIEWER`; `USAGE_VIEWER` alone cannot read
    `QUERY_HISTORY`);
  - BigQuery `INFORMATION_SCHEMA.JOBS_BY_PROJECT` (`bigquery.jobs.listAll`);
  - Databricks `system.query.history`.

  Without it, rank by duration only and say that cost is *estimated* (time × warehouse rate).
  If a right is missing, say which and carry on with durations.
- **Access history (optional)** for unused models: Snowflake `ACCESS_HISTORY`, BigQuery
  `JOBS_BY_PROJECT.referenced_tables`.
- **Git** read access to the dbt repo (selectors, materialisations, configs); write access to open
  a branch or PR after approval.
- **Editions:** dbt Core 1.x and 2.x. Microbatch needs 1.9+. Per-model cost needs query tags,
  job labels or Orchestra enrichment.

## Data sources

- `run_results.json`: per node `unique_id`, `status`, `execution_time`, `timing` (compile and
  execute phases), `adapter_response` (rows affected, bytes processed on BigQuery, query id on
  Snowflake). One file per invocation; `args` shows the command and selector.
- `manifest.json`: `config.materialized`, `config.incremental_strategy`, `depends_on`, `child_map`,
  `exposures`, `sources` (with `loaded_at_field`), hooks (`on-run-start` / `on-run-end` appear as
  `operation.<project>.<project>-on-run-end-<n>` nodes in run_results).
- Orchestra `list_operations`: per-node rows across runs; aggregate to node totals.

### Snowflake cost per model

Join the dbt query tag or query comment to the node. `credits_attributed_compute` excludes idle
time, so it is the fair per-query cost.

```sql
-- cost per dbt node, last 30 days (metadata only; LIMIT bounds the result)
select
  coalesce(try_parse_json(q.query_tag):node_id::string,
           regexp_substr(q.query_text, '"node_id": "([^"]+)"', 1, 1, 'e')) as node_id,
  count(*)                              as queries,
  sum(q.execution_time) / 1000          as exec_s,
  sum(q.queued_overload_time) / 1000    as queued_s,
  sum(a.credits_attributed_compute)     as credits
from snowflake.account_usage.query_history q
left join snowflake.account_usage.query_attribution_history a using (query_id)
where q.start_time >= dateadd(day, -30, current_timestamp())
  and q.warehouse_name = '<dbt_warehouse>'
  and (q.query_tag ilike '%node_id%' or q.query_text ilike '%"app": "dbt"%')
group by 1
order by credits desc nulls last
limit 200;
```

Compare `queued_s` with `exec_s`: when queueing is the larger share, the problem is warehouse
concurrency or size, not the model (hand off to `right-size-snowflake-warehouses`).

Lever: a per-model `snowflake_warehouse` config sends only the heavy models to a larger warehouse, instead of upsizing the whole run.

### BigQuery cost per model

dbt-bigquery sets job labels from the query comment when `query-comment: {job-label: true}` is on
(for example a `node_id` label). Without labels, match on query text.

```sql
select
  (select value from unnest(labels) where key = 'node_id') as node_id,
  count(*) as jobs,
  sum(total_bytes_billed) / pow(1024, 4) as tib_billed,
  sum(total_slot_ms) / 3.6e6 as slot_hours
from `region-<region>`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
where creation_time >= timestamp_sub(current_timestamp(), interval 30 day)
  and job_type = 'QUERY'
group by 1 order by tib_billed desc limit 200;
```

Use `maximum_bytes_billed` on your own diagnostic queries. Slot or reservation problems go to
`reduce-bigquery-compute-costs`.

### Databricks

`system.query.history`, using the query tags dbt-databricks sets with model metadata for
attribution. SQL tuning of one statement goes to `tune-databricks-sql-query-performance`.

## Model-level levers, with dbt Core specifics

- **Materialisation, incremental, microbatch:** as in the core step 5. Strategies: `merge`,
  `append`, `insert_overwrite` (BigQuery, Spark/Databricks), `delete+insert` (Snowflake, Postgres).
  Append-only events with a unique id: merge on the id with a lookback, or append if duplicates
  are impossible. Add `incremental_predicates` or cluster the target on the date so the merge does
  not scan the whole target. Pick the strategy with the gates in the core step 5 — `merge` is the
  most expensive of the four and the example below is not a default to copy.

  ```sql
  {{ config(materialized='incremental', unique_key='event_id',
            incremental_strategy='merge', on_schema_change='append_new_columns',
            cluster_by=['event_date']) }}
  select ... from {{ ref('stg_events') }}
  {% if is_incremental() %}
  where loaded_at > (select dateadd(day, -{{ var('events_lookback_days', 3) }}, max(loaded_at)) from {{ this }})
  {% endif %}
  ```

  Microbatch alternative (1.9+): `materialized='incremental', incremental_strategy='microbatch',
  event_time='event_ts', batch_size='day', lookback=3, begin='<date>', full_refresh=false`, with
  `event_time` configured on the upstream models.
- **Hooks:** a slow `on-run-start` or `on-run-end` hook (observability packages uploading run
  results) was the slowest operation in an internal case, and runs stall in start hooks on
  projects with 5k+ tests. Propose moving it to a separate, less frequent task (for example one
  `dbt run-operation` after the last build of the day), not deleting it.
- **Threads:** too low for warehouse concurrency (idle warehouse while models wait), or so high
  that queries queue (queued time rising after a thread increase).
- **Parsing is a fixed cost per invocation:** `--vars` or a profile change forces a full
  re-parse; dbt 1.12's v2 parser and dbt v2 parse much faster; large DAGs parse slowly
  (dbt-core #10434). Several `;`-separated commands each parse again.
- **Tests:** `config: {where: "event_date >= dateadd(day, -3, current_date)"}` on relationships or
  unique tests over large tables; `limit`/sampling for diagnostics; remove duplicates across jobs.
- **Unused models:** as in the core step 5. dbt_project_evaluator's performance rules help find
  chains and fan-outs.

## Gotchas

- Under Orchestra SAO, skipped models cost nothing, but tests still run every time, so test cost
  matters more.
- BigQuery: partition and cluster to match filters; `maximum_bytes_billed` guards cost;
  `require_partition_filter` stops full scans downstream.
- `execution_time` of an incremental model reflects the incremental load only; an ephemeral model
  shows zero (its cost is inside its parents).
- A manual `--full-refresh` or backfill invocation (visible in run_results `args` or the task's
  command) is not a baseline run: exclude it and report it separately, and use it as the measured
  cost of a full refresh.
