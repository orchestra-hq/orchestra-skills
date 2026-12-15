---
name: optimise-dbt-project
description: >-
  Audit a dbt project for warehouse cost and runtime, then report findings
  ranked by estimated saving. Works on BigQuery, Snowflake, Databricks and
  Redshift. Covers incremental candidates (temporal upstreams, update
  timestamps, how the source is synced), duplicated CTEs, joins and
  aggregations, slow or inefficient tests, partitioning/clustering/sort keys
  set from how downstream models read each table, materialisation fit, build
  frequency, unused models and column pruning. Use when the user asks to
  optimise a dbt project, cut warehouse spend, speed up a dbt build, find
  incremental candidates, find slow tests, or asks whether a model should be
  clustered, partitioned or materialised differently. Read-only until the
  user approves changes.
---

# Optimise a dbt project

Find where a dbt project spends warehouse compute, and propose changes ranked by saving.

**Every finding needs evidence.** Cost evidence comes from query history; structural evidence comes from the code. If there's no cost data, say so: label the finding *unverified* and leave out the savings estimate. Never invent a number.

## Safety

- Stay read-only until the user approves. That means SELECT on query history and metadata views, `dbt parse` / `dbt compile` / `dbt ls`, and `EXPLAIN` or dry runs.
- Never run `--full-refresh`, DDL, `OPTIMIZE`/`VACUUM`, or warehouse resizing unless the user asks.
- When changes are approved, match the project's existing config conventions (how incrementals, keys and tags are written). Read two or three neighbouring models first.

## 1. Identify the warehouse and load its adapter file

Get the adapter from `target/manifest.json` (`metadata.adapter_type`), `profiles.yml` `type:`, or the installed `dbt-<adapter>` package. Then read the matching file. It holds the query-history SQL, the physical-layout levers and the incremental strategies for that warehouse:

| Adapter | File |
|---|---|
| `bigquery` | `references/warehouses/bigquery.md` |
| `snowflake` | `references/warehouses/snowflake.md` |
| `databricks` / `spark` | `references/warehouses/databricks.md` |
| `redshift` | `references/warehouses/redshift.md` |

For any other adapter (Postgres, DuckDB, ClickHouse, Fabric…), apply the generic checks and use what that warehouse offers (indexes, sort order, partitions). Say which levers you couldn't assess.

**Don't carry levers across warehouses.** Snowflake has no `partition_by`. Redshift tunes with dist and sort keys, not `cluster_by`. On Databricks, liquid clustering is preferred over partitioning. Recommending a lever from the wrong warehouse is the most common mistake this skill exists to prevent.

## 2. Gather evidence once

1. **Artifacts**: run `dbt compile` so `target/manifest.json` and `target/compiled/` are current. The duplication and access-pattern checks read **compiled** SQL.
2. **Cost per dbt node** over about 30 days of query history: runs, compute (slot-hours / credits / DBUs / elapsed), data scanned, and p95 duration.
   - dbt's default query comment writes `"node_id": "model.<project>.<name>"` into each query it runs, so a regex on the query text ties cost back to nodes on every warehouse.
   - The adapter file has the SQL.
   - Split models from tests (`node_id` starting `test.`).
3. **Table size and layout**: rows, bytes, partitions or clustering state. See the adapter file.
4. **Readers per table**: dbt children (`child_map` in the manifest) vs. non-dbt readers (BI tools, people) from query history.
5. **Fallback**: with no query-history access, use `target/run_results.json` timings, ideally from several runs, plus row counts. Otherwise do a static audit and mark findings unverified.

Start from the top ~15 nodes by compute. Cost is usually concentrated, so don't audit every model evenly.

## 3. Run the checks

| Check | Reference |
|---|---|
| Incremental candidates, and the health of existing incrementals | `references/incremental.md` |
| Duplicated CTEs, joins and aggregations | `references/duplication.md` |
| Slow or inefficient tests | `references/tests.md` |
| Partitioning, clustering and sort keys from downstream access patterns, plus materialisation fit | `references/physical-layout.md` |
| Extras: build frequency, unused models, `select *`, fan-out joins, cache-busting SQL, CI cost, … | `references/other-checks.md` |

If the project uses `dbt_project_evaluator`, don't restate its structural findings. Reference the rule and add only the cost angle.

## 4. Report

One table, sorted by estimated monthly saving:

| # | Finding | Node | Evidence | Proposed change | Est. saving | Risk / effort |
|---|---|---|---|---|---|---|

- **Evidence** gives numbers and their source, e.g. "query history: 420 slot-h over 600 runs, p95 90s; 12 dbt readers". For unverified findings, give the structural evidence and the query that would confirm it.
- Lead the risk column with **Full refresh needed** or **Changes semantics** when either applies.
- Estimate conservatively. An incremental conversion keeps roughly (lookback window ÷ history) of the scan; pruning keeps (partitions read ÷ total).
- **Savings overlap; don't add them up.** Fixing build frequency shrinks every per-build saving, and materialising a shared model shrinks its children's savings. Rank by standalone saving. For each finding below the first, say how much it's worth once the findings above it are applied, and give a combined total computed in that order, not a sum.
- Say explicitly which findings are small next to the top ones, so the user knows where to stop.
- Close with one line per area you checked and found nothing in, so the user knows what was covered.

## 5. Apply (only once approved)

- One finding per change or commit.
- Build `<node>+` on a dev target.
- Compare compute before and after, from query history or `EXPLAIN` / dry run.
- Report the measured difference, not the estimate.
- **When a fix changes joins, dedupe or grain** (removing a fan-out join or a `distinct`, extracting a shared model, converting to incremental): state the model's grain and add or keep a uniqueness test on it. A dropped `distinct` without a test is a silent duplicate waiting to happen.
- **When a fix makes builds less frequent:** flag any column computed at build time that must stay current (`current_date()`-relative ages, `refreshed_at` used as "now"). It goes stale between builds, so move it to query time (BI layer or a view) if it matters.

## Related skills

- `configure-dbt-build-after` and `configure-dbt-source-freshness`: the fix for models rebuilt more often than their sources change.
- `orchestra-dbt-slim-ci-setup`: CI cost.
- `databricks-cost-drivers` / `databricks-cost-audit`: Databricks spend outside dbt (clusters, jobs, warehouses).
