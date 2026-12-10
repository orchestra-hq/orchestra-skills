# dbt Core on Orchestra compute: compute minutes, limits, timeouts

Loaded for `DBT_CORE_EXECUTE` on Orchestra-hosted compute, and always when the trigger is "Daily
compute limit reached", a task timeout or slow task start. Needs no warehouse access. Read
[dbt-core.md](dbt-core.md) too for model-level levers.

## Billing unit

Orchestra compute minutes, billed per minute at the standard size. A larger container counts as
more minutes; dbt Core is charged at 2 vCPU. Every minute of the task counts: clone,
install, `dbt debug`, `dbt deps`, parse and the command itself, on every attempt.

## Prerequisites

- **Orchestra reads:** `list_pipelines` and `get_pipeline` (schedules, `configuration` with
  `retries`, `timeout`, `concurrency`, and task parameters); `list_pipeline_runs`;
  `list_task_runs` (durations, attempts, cpu and memory run parameters);
  `download_task_run_log` (phase timings); `get_integration_state_for_state_aware`.
- **Orchestra writes, after approval only:** `validate_pipeline`, then `update_pipeline`; or a PR
  to the git-backed pipeline repo (never `update_pipeline` on a git-backed pipeline).
- **Editions:** plans with a daily dbt compute-minute limit benefit most. On self-managed compute
  (`compute_resource_id`) minutes are billed by the customer's cloud, but this is still useful for
  runtime.
- **Limit or container-size change requested:** draft a short support / account-owner request
  (current usage, days hit, what was already done).

## Procedure specifics

1. **Measure** the last 14 days: dbt Core minutes per day, pipeline, task, trigger (schedule, CI
   or manual) and environment. Mark the days that hit the limit and the time of day it was
   reached. The plan limit is usually not readable: **infer it** from the cumulative minutes at
   the first "Daily compute limit reached" failure on each hit day, and say it is inferred.
2. **Break down runs** from the logs into clone, install, `dbt debug` / `deps`, parse and command
   time. Count attempts per task run, and why each retry happened.
3. **Waste classes:**

   | Waste | Signal | Change |
   |---|---|---|
   | Over-frequent or overlapping schedules | Runs more often than sources load; two pipelines building the same models (for example an hourly and a daily full build colliding at 06:00) | Align the schedule to source loads, split selectors, or enable SAO (check its reuse rate if on). Freshness impact vs SLA for each. |
   | Runs stacking up | Next scheduled run starts while the previous one (or its retries) is still running | `configuration.concurrency.max_active: 1` with `on_limit: QUEUE` for production; `QUEUE_LATEST` for CI. The default `on_limit` is `SKIP`. |
   | Redundant setup | `dbt deps` or `dbt debug` in `commands` | Remove them: Orchestra already runs both during task boot. |
   | Repeated parsing | Several `;`-separated commands, each re-parsing | One `dbt build` with a selector. |
   | Slow installs | PIP with large requirements; monorepo clones | `package_manager: UV`; `shallow_clone_dirs` for monorepos. |
   | Monolithic build failing late | Long tag-list `dbt build` failing near the end | Selectors, split tasks with `depends_on`, or SAO. |
   | Retries from the start | `retries` > 0 rerunning the whole build after a deterministic failure (a failing test fails identically) | Fewer automatic retries (0–1), rerun-from-failure or `dbt retry`; fix or alert on the failing test instead. |
   | Hangs | Long gaps with no log output; task runs to the 6 h org timeout | Task `timeout` just above p95 duration; profile `connect_timeout` and query timeouts. |
   | Full CI builds | CI runs `dbt build` of everything on every commit | Hand off to `orchestra-dbt-slim-ci-setup`. |

4. **Estimate** minutes saved per change (minutes per run × runs avoided, or phase minutes ×
   runs), and whether the projected daily total then stays under the inferred limit, with
   headroom on failure days.
5. **Propose** YAML diffs and the dbt-side hand-offs (`configure-dbt-build-after`,
   `configure-dbt-source-freshness` for SAO). Validate the YAML with `validate_pipeline` before
   presenting it as ready.
6. **Verify** over the next 7 days: minutes per day, limit hits, timeouts, and freshness
   unchanged or within SLA.

### Example diff (for approval, not applied)

```yaml
schedule:
  - cron: '30 0,6,12,18 * * ? *'   # 6-field EventBridge cron; was '0 * * * ? *': 4 runs/day after source loads
    timezone: UTC
configuration:
  retries: 1                        # was 3: retries reran the whole build after a failing test
  timeout: 2700                     # just above p95 duration
  concurrency:
    max_active: 1
    on_limit: QUEUE
pipeline:
  main:
    tasks:
      dbt_build:
        integration: DBT_CORE
        integration_job: DBT_CORE_EXECUTE
        parameters:
          commands: 'dbt build'      # was 'dbt deps; dbt debug; dbt build'
          package_manager: UV        # was PIP
```

## Limits and gotchas

- The organisation task timeout defaults to **6 hours**. A task `timeout` should sit just above
  the p95 duration.
- Concurrency is per pipeline, environment and, for git-backed pipelines, branch. Orchestra never
  cancels running runs. `max_active` and `on_limit` can be `${{ ENV.VAR }}` so CI and production
  differ.
- SAO skips unchanged models but always runs tests, seeds and snapshots. State is keyed by fully
  qualified table name, so CI and production must write to different schemas.
- Task boot runs clone, install, `dbt debug` and `dbt deps`. uv installs and sparse clones shorten
  it.
- Self-managed compute (`compute_resource_id`) moves minutes off the Orchestra plan for heavy jobs.

## Edge cases

- The limit is hit by CI bursts, not production: fix CI concurrency first.
- Pipelines managed in git: change them by PR, not `update_pipeline`.
- Several environments with different limits per environment variable: change the environment
  variable, not the YAML.
