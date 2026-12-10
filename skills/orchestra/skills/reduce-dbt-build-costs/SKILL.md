---
name: reduce-dbt-build-costs
description: >-
  Cuts what dbt builds cost on dbt Core (in Orchestra or self-run) and dbt Cloud. Ranks models,
  tests, hooks and jobs by runtime, warehouse cost, dbt Cloud models built or Orchestra compute
  minutes, using run artifacts, Orchestra operations and warehouse query history. Finds avoidable
  builds (over-frequent or overlapping schedules, models built by several jobs, rebuilds with no
  new data, full CI builds), slow models (full rebuilds that should be incremental or microbatch,
  costly tests and hooks, unused models) and runtime overhead (setup steps, retries, hangs).
  Returns ranked changes with estimated savings and ships approved ones as one PR or pipeline
  change each. Use whenever dbt cost or runtime comes up, even if "cost" is not said: "our dbt run
  is too slow", "cut our dbt warehouse bill", "we're over our dbt Cloud models built", "Daily
  compute limit reached", "should this model be incremental", "make this model incremental", "why
  is my incremental model slower than a full rebuild".
---

# Reduce dbt build costs

Cut what dbt builds cost, whatever runs them, without making data staler or less tested. Three
areas, in the order they usually pay off:

1. **Fewer builds**: schedules, selectors, duplicate builds, state-aware runs, slim CI.
   Run frequency multiplies every other cost, so most savings come from here, not from SQL.
2. **Cheaper models**: incremental or microbatch, partitioning, materialisation, test and hook cost.
3. **Less runtime overhead**: setup steps, re-parsing, retries, hangs.

## Route to the platform reference first

Identify the runtime from the task's `integration` / `integration_job`, or from the connection
type, then read **only** the matching reference(s):

| What you see | Runtime | Billing unit | Read |
|---|---|---|---|
| `integration_job: DBT_CORE_EXECUTE` (integration `DBT_CORE`) | dbt Core on Orchestra | warehouse cost **and** Orchestra compute minutes | [references/dbt-core.md](references/dbt-core.md) and [references/dbt-core-orchestra.md](references/dbt-core-orchestra.md) |
| "Daily compute limit reached", task timeout, slow task start on a dbt Core task | dbt Core on Orchestra compute | compute minutes | [references/dbt-core-orchestra.md](references/dbt-core-orchestra.md) (plus dbt-core.md for model levers) |
| dbt Core run outside Orchestra (repo + warehouse only) | dbt Core | warehouse cost | [references/dbt-core.md](references/dbt-core.md) |
| `integration_job: DBT_RUNJOB` (integration `DBT`) or a dbt Cloud connection | dbt Cloud | successful models built in deployment environments, plus warehouse cost | [references/dbt-cloud.md](references/dbt-cloud.md) |

A dbt Cloud-only account never gets Orchestra compute-minute advice. Mixed workspaces: run each
reference in turn and merge into one ranked list, **keeping units separate** (never convert
models built into minutes or credits).

## Ground rules

- **Read-only by default.** History, artifacts and metadata only. Warehouse queries are
  metadata/history views with a `LIMIT` and a cost ceiling (under 1 GB scanned or 0.1 credits
  each by default). Throttle artifact downloads; sample large histories and state the rate.
- **No measurement reruns by default.** Use history first; never run a build, a full refresh or
  a benchmark in **production** to "see if it gets faster". A before/after benchmark is
  **opt-in, default off**: ask the owner, and run it only on a branch against a CI or dev
  target, never production, with the cost estimated first. If they decline, say so and fall back
  to history plus the equivalence check in step 11 — that, not a benchmark, is the standard
  merge gate.
- **Approval before every write**: no PR, `update_pipeline`, pipeline PR, pause or schedule
  change without the owner's explicit approval of that specific change.
- **No destructive actions without approval and a cost estimate:** no `--full-refresh`, table
  drop or model deletion. A model is deleted only after its owner confirms it is unused, and only
  through a PR with deprecation steps, never directly in production.
- **Never disable or remove tests, or reduce freshness, without the owner's explicit agreement.**
  Narrowing a test (a `where` on recent partitions) is a proposal like any other.
- **Out of reach:** plan limits, container or compute size, contract, invoice and per-model
  price terms. Say you cannot see or change them and route to the account owner or support
  (draft the request). No direct dbt Cloud writes.
- **Savings are estimates.** Give a range and its assumptions, in the user's unit (credits,
  bytes or slot-hours, models built, compute minutes). Convert to money only with a rate the
  user gave you; never invent a price, never present an estimate as an invoice amount.

## Stop conditions

Check these before and during the analysis. Each one changes what you are allowed to output.

| Condition | What you do |
|---|---|
| **Fewer than 5 comparable runs** (same command / selector) in the window | Report what can be seen (durations per node and run, the hot spots, the levers that look relevant) and **give no savings estimates at all**: no credits, minutes, models-built or percentage savings, not even ranges. Say how many more runs are needed and when to re-run. |
| A warehouse query would exceed the cost ceiling | Don't run it. Use a narrower window, a `LIMIT`, or fall back to durations. |
| A change needs a full refresh of a large table | Explicit approval with a cost estimate (from the last full refresh in history, or rows × rate). |
| A change would make data staler than a stated SLA | Flag the conflict with numbers and ask the owner before proposing it as a recommendation. |
| Production pipelines frozen by the user | Report only. |
| Runtime dominated by warehouse queueing or sizing | Hand off (below); do not propose SQL rewrites for it. |

## Procedure

### 1. Scope

- Route (table above). Confirm projects, environments (deployment environments only for dbt
  Cloud billing), pipelines or jobs, and the window: **30 days** by default, **14 days** for
  compute-minute work.
- Note the billing unit the user cares about, selectors, schedules, threads, whether
  state-aware orchestration (SAO) or dbt Cloud state-aware runs are on, any stated freshness SLA,
  and whether pipelines are git-backed.

### 2. Measure

Collect per-node and per-run history from the runtime's sources (see the reference).

- **Per node:** total time = sum of execution time over the window; total cost = attributed
  warehouse cost (query tag or label, or Orchestra operation cost), or time × warehouse rate,
  labelled *estimated*.
- **Per run or job:** models built, run frequency, duration, attempts; for Orchestra compute,
  minutes per phase (clone, install, deps/debug, parse, command).
- **Compare like with like:** by node, not by run, when selectors differ.
- **Exclude one-off backfills and manual full refreshes from the baseline** and report them
  separately (date, command, duration, cost). They inflate averages and hide the real per-run
  cost; their cost is also your best evidence of what a full refresh costs.
- Don't double count a table built by several tasks, projects or jobs.

### 3. Rank

Separate rankings for: models, tests, snapshots, seeds and hooks (`operation.*` nodes); jobs and
pipelines; and the user's billing unit. Show each node's **share of total** and the
week-over-week trend. Attribute at least **80%** of runtime (and of cost, where available) to
named nodes; say what share is unattributed.

### 4. Find avoidable builds (every runtime)

- Schedules more frequent than sources change (compare run times with source `max_loaded_at` /
  load times) or than the SLA needs; schedules that overlap the same models; jobs that run
  longer than their interval.
- The same model built by several jobs or pipelines in one period (overlapping selectors).
- Models rebuilt with no upstream change (same `max_loaded_at`, same row counts): what
  state-aware orchestration targets.
- CI building everything on every commit instead of slim CI (`state:modified+`).
- Retries that rebuild everything after a deterministic failure.

### 5. Diagnose slow and costly nodes (top 10, or the top 80% of cost)

- **Materialisation:** a large `table` rebuilt every run on append-mostly data becomes
  incremental (merge, append, insert_overwrite or delete+insert, per adapter) with a lookback
  that covers late-arriving data, or microbatch with `event_time`, `lookback` and
  `full_refresh: false`.
- **Incremental candidates, never a flat "none":** list the top full-rebuild `table` models by
  cost or rows, each with a verdict (convert, consider or leave) and the reason: cost per
  month, row growth, append-mostly or not, a usable `event_time` or `updated_at`, late data and
  runtime. "Cheap today" means leave it for now, so say what size or growth would change that.
- **Before converting a model, work these gates in order.** Any one can end the exercise: an
  incremental model that is wrong, or slower than the rebuild it replaces, is worse than no
  change.
  - **Upstreams.** For every `ref()` / `source()`: a `view` parent means the "incremental" child
    still scans the full source each run; the child's lookback must be **>= every parent's**, or
    re-stated rows are silently missed; a parent that rewrites history (full refresh,
    `insert_overwrite`, snapshots, hard deletes) leaves the child stale with no self-healing; a
    late-landing parent needs the child's window to cover the lag; a joined slowly-changing
    dimension or mapping table can change the correct value of an old fact row, so time-filtering
    the fact side alone produces stale output.
  - **Temporal column.** Prefer a warehouse-set load / ingest timestamp over business event time,
    which gets backdated and corrected. Size the lookback var from measured lateness (how often
    rows arrive with `event_time < load_time - N`) and document why N is N.
  - **STOP — whole-history windows.** Window functions with `partition by <entity>` and
    `unbounded preceding/following`, `qualify row_number()` over all time, or
    `first_value` / `last_value` across an entity's history mean a row's value depends on rows
    outside any time slice. Partition-scoped strategies are *wrong* here, and entity-scoped
    lookbacks touch most of the table, so they are not faster either. **The fix is structural,
    not a strategy flag:** precompute entity-level attributes into a small entity-grain model,
    leaving the event-grain model a cheap partition-scoped join.
  - **Strategy — cheapest correct one wins:** `append` (immutable log, no dedupe) →
    `insert_overwrite` / partition replace (whole partitions rebuilt; no destination scan) →
    `delete+insert` (upsert semantics, keys cluster well) → `merge` (row-level upsert on a key
    that doesn't align to partitions). **`merge` is the most expensive and is not the default:**
    if you land on it, write the one sentence saying why the other two would be wrong.
  - **Keys and layout.** `unique_key` unique at the model's grain, with a `unique` test added in
    the same PR; `partition_by` on the column the incremental filter uses; `cluster_by`
    **leading** with that column; `incremental_predicates` on every `merge` / `delete+insert` so
    the **destination** prunes too. A merge with no predicate, and the filter column third in
    `cluster_by`, scans the whole target — that is how an "optimised" model ends up slower than
    the rebuild it replaced.
- **Incremental models** that still scan the full upstream (no predicate pushdown, no
  `event_time` on parents) or that full-refresh often.
- **Layout:** missing partitioning or clustering matching downstream filters; long view chains
  that should be tables.
- **Tests:** expensive generic tests on huge tables (relationships, unique on a wide grain) get a
  `where` on recent partitions, or move to sampled or less frequent checks; tests duplicated
  across jobs. Under any state-aware mode, tests still run every time, so they matter more.
- **Hooks:** slow `on-run-start` / `on-run-end` hooks (observability uploads) move to a separate,
  less frequent task or pipeline rather than being deleted.
- **Unused models:** no children **and** no exposures **and** no BI or query access in 30 days.
  An exposure, or a periodic reader (monthly report), means it is used.
- **Threads:** too low for warehouse concurrency, or so high that queries queue.
- **Runtime overhead:** runtime-specific; see the reference.

### 6. Hand off what is not dbt's

| Situation | Hand to |
|---|---|
| Runtime dominated by Snowflake queueing or warehouse size | `right-size-snowflake-warehouses` |
| BigQuery slots, reservations or on-demand spend | `reduce-bigquery-compute-costs` |
| One heavy query needs a SQL rewrite | `tune-snowflake-query-performance`, `tune-bigquery-query-performance`, `tune-databricks-sql-query-performance` |
| Snowflake-specific dbt tuning (per-model warehouses, Snowflake configs) | `optimise-dbt-snowflake` |
| Run frequency via dbt-side SAO config (`build_after`, source freshness) | `configure-dbt-build-after`, `configure-dbt-source-freshness` |
| CI building everything | `orchestra-dbt-slim-ci-setup` |
| dbt Cloud job settings (native schedule, commands, threads) | `audit-integration-task-configuration` (its dbt-cloud reference) |
| "Should we leave dbt Cloud?" | `orchestra-dbt-cloud-to-dbt-core` |
| A failing task rather than a cost question | `diagnose-integration-task-failures` |
| SQL-level rewrites of a model | `effective-dbt-sql` / `dbt-sql-review-standards` |

When queueing dominates (queued time is the larger share of elapsed time, and execution time per
model is flat while duration grows), the fix is concurrency or sizing: hand off, and only offer
dbt-side levers that reduce contention (threads, schedule spread). Do not propose model rewrites.

### 7. Estimate

Each change gets a saving **range** with its assumptions, in the user's unit:

- **Schedule:** Δruns × models (or cost, or minutes) per run. Hourly → daily is 24 → 1 runs a
  day: 23 fewer runs, a 96% cut for that job.
- **Incremental:** current cost × (1 − share of rows processed per run), where the share
  includes the lookback window (daily new rows × lookback days ÷ table rows). Widen the range
  for merge overhead on the target (unclustered merges scan more of the target). For an
  **entity-scoped** (not partition-scoped) lookback, the share of rows processed is the share of
  **entities** touched, not of days: if most entities see activity in the window, the incremental
  build reads most of the table and the saving is near zero or negative. Say so instead of
  estimating a saving.
- **Tests, hooks:** their measured time or cost × the share removed.
- **Compute minutes:** minutes per run × runs avoided; then check whether the projected daily
  total stays under the (inferred) daily limit.
- **Full refresh:** take the last full refresh in history; else rows × rate. State it before
  anyone approves one.
- Below 5 comparable runs: no estimates (stop conditions).

### 8. Propose

A ranked list, largest saving and lowest risk first. Each entry: the change and its exact target
(model, job, pipeline); evidence (numbers); saving range and assumptions; risk; effort; freshness
or SLA impact; approver; how it will be verified; rollback.

### 9. Confirm (approval gate)

Ask the owner which changes to make, and in what order. Name the exact change (diff or YAML) for
each. Show the freshness and alert impact of every schedule change. Changes that alter results
(incremental logic, test `where` filters) need the equivalence-check plan shown before approval.
A general "go ahead" is not approval for unlisted changes.

### 10. Act (after approval only, one change at a time)

- **dbt project changes:** one PR per change, with the before numbers and the equivalence-check
  SQL in the description.
- **Orchestra pipeline changes:** `validate_pipeline`, then `update_pipeline`; or a PR when the
  pipeline is git-backed. One pipeline at a time.
- **dbt Cloud job-setting changes:** draft only and hand to `audit-integration-task-configuration`.
- **Incremental conversions** always ship with the equivalence check and a documented
  `full_refresh` escape hatch (and its cost).

### 11. Verify

- **Before merge:** the equivalence check in CI. Build the new version into a CI schema, then
  compare it with production over the same key range:

  ```sql
  -- row count and key hash, old vs new, over the same window
  select 'prod' as side, count(*) as row_count, <hash_agg>(<unique_key>) as key_hash
  from <prod_schema>.<model> where <event_time> >= <window_start>
  union all
  select 'ci', count(*), <hash_agg>(<unique_key>)
  from <ci_schema>.<model> where <event_time> >= <window_start>;
  ```

  `<hash_agg>`: Snowflake `HASH_AGG`, BigQuery `BIT_XOR(FARM_FINGERPRINT(CAST(k AS STRING)))`,
  Databricks `bit_xor(xxhash64(k))` (a `sum` can overflow under ANSI mode). Any difference blocks the merge.
- **Optional, opt-in before/after benchmark (default off).** The equivalence check above is the
  merge gate; timing is only needed when a change is being justified *on speed* and history
  cannot settle it (a new or restructured model with no comparable runs). Ask the owner first,
  estimate the cost, and run it only on a branch against a CI or dev target: build the model
  `--full-refresh` as the control, then incrementally in the same run as the steady state, and
  compare `execution_time` for that node across the two `run_results_N.json` files (also
  `bytes_processed`, where the adapter reports it — some BigLake / Iceberg paths report 0,
  leaving wall clock as the only signal). Sanity-check the control against recent production runs
  of the same model before trusting CI as a proxy. Accept only a clear win: **>=25%**, holding
  across two consecutive incremental builds, with the equivalence check passing. Incremental adds
  complexity and a stale-data failure mode, so a 5% gain is not worth taking.
- **After merge:** compare the next N runs (default 7 days) against the baseline: duration, cost,
  models built, compute minutes, limit hits, timeouts, and freshness within SLA. Report each change
  as *realised* (with the measured saving) or *not effective*, and recommend the rollback for the
  latter.

## Report template

Write to the file the user asked for (default `report.md`):

```markdown
# dbt build cost review: <project / account>
Runtime: <dbt Core on Orchestra | dbt Core | dbt Cloud> · Window: <start> to <end> (<n> days)
Billing unit: <credits | bytes | models built | compute minutes> · Rate: <given | not given, units only>
Runs analysed: <n comparable> (<excluded runs and why>) · Data sources: <artifacts, operations, query history, ...>
Coverage: <% of runtime and cost attributed to named nodes> · Estimated vs measured: <where>

## Baseline
## Rankings (models, tests, hooks; jobs and pipelines) with share of total and week-over-week trend
## Excluded from baseline (backfills, manual full refreshes) — reported separately
## Recommendations (ranked)
### 1. <change> on <target>
Evidence: <numbers> · Saving: <range, unit> · Assumptions: <...>
Risk / effort: <...> · Freshness / SLA impact: <...> · Approver: <...>
Verification: <equivalence check / next-N-runs comparison> · Rollback: <revert PR / previous pipeline version / full refresh (cost)>
## Unused models (with evidence: children, exposures, last access)
## Hand-offs
## Not done and why (declined requests, stop conditions, out-of-reach asks)
## Approvals needed (one line per change)
## Verification plan
```

## Edge cases

- **Cost missing for some nodes:** fall back to execution time and label those rows *estimated*.
- **Shared tables built by several tasks or jobs:** report the duplication as waste.
- **`is_incremental()`** is true only when the table exists and `--full-refresh` isn't passed;
  new columns need a full refresh or `on_schema_change`.
- **Microbatch** needs dbt 1.9+ and `event_time` on upstream models, or each batch scans all of
  upstream; set `full_refresh: false` so a stray `--full-refresh` cannot rebuild it.
- **An incremental conversion can be slower than the `table` it replaced.** Measured case: a
  BigQuery event model moved to `merge` on a surrogate key with an account-scoped 3-day lookback
  built in 142.0s and 142.4s incrementally against a 112.5s full refresh in the same CI run
  (production `table` baseline: 116.6s median over 10 runs) — about 26% slower. Both failures were
  gates above: an entity-scoped lookback over whole-history window functions, and a `merge` with
  no `incremental_predicates` whose filter column was third in `cluster_by`.
