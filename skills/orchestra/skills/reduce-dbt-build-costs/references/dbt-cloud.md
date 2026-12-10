# dbt Cloud: models built, Admin and Discovery APIs, job selectors

Loaded for `DBT_RUNJOB` tasks, or any agent with a dbt Cloud (`DBT`) connection, including dbt
Cloud users who don't trigger jobs from Orchestra. The dbt Cloud path is **drafts only against
dbt Cloud itself**: this skill makes no direct dbt Cloud writes.

## Billing unit

dbt Cloud bills on **successful models built in deployment environments**, and the same builds
drive warehouse spend. Per dbt's pricing docs, scheduled, API-triggered and CI (pull request)
builds count, including the successful models of a run that later fails; development (IDE) builds,
tests, seeds, snapshots and ephemeral models do not. Older contracts can differ, so reconcile
against the usage view to confirm which runs count, and report seeds and snapshots in their own
columns rather than in the models-built total. You cannot see contract prices or invoice
terms: report "estimated models built", never money, unless the user gives a per-model rate.

## Prerequisites

- **dbt Cloud connection** granted to the agent. **Job Viewer** on each project is enough for
  jobs, runs and artifacts. Orchestra's recommended Job Admin token works, but its write rights are
  never used here.
- **Discovery API** needs a Starter or Enterprise-tier plan and a token with metadata access
  (Metadata Only or Job Viewer). If it is unavailable (plan or 403), **fall back to run artifacts
  and say so** in the report.
- **Optional:** a read-only warehouse connection (Snowflake `ACCOUNT_USAGE.QUERY_HISTORY`, BigQuery
  `INFORMATION_SCHEMA.JOBS` via the dbt query tag or comment) for cost per model; Orchestra
  operations and the cost collected by "collect additional metadata" for Orchestra-triggered jobs;
  git read access for selectors and materialisations.
- **Orchestra tools (optional):** `list_pipelines`, `get_pipeline`, `list_pipeline_runs`,
  `list_task_runs`, `list_operations`, `get_task_run`, for Orchestra-triggered jobs.
- **Editions:** the artifact path works on all plans. Discovery and state-aware / dbt State checks
  run only where the plan offers them. Label Fusion-only features as such.
- **No artifacts** (access, retention, failed runs): report the gap.

## API specifics

- **Admin API v2:**
  - `GET /api/v2/accounts/{account_id}/jobs/` and `/jobs/{id}/`: settings, triggers, schedule
    (cron), `execute_steps`, deactivation state, environment.
  - `GET /api/v2/accounts/{account_id}/runs/?job_definition_id=…&include_related=["run_steps","job","environment"]`
  - `GET /runs/{run_id}/`
  - `GET /runs/{run_id}/artifacts/run_results.json` (and `manifest.json`, `sources.json`), per step
    with `?step=<n>`.
- **Admin API v3:** projects and environments, including `type` (deployment / development) and
  `deployment_type` (production, staging), to restrict the count to deployment environments.
- **Discovery API (GraphQL):** `modelHistoricalRuns` with `executionTime` per model; environment
  applied state; test results; source freshness.

## Counting models built

1. For each **successful** run in the window (and the successful nodes of errored runs, which also
   count as built), fetch `run_results.json` per step.
2. Count nodes with `resource_type: model` (from the `unique_id` prefix `model.`) and
   `status: success`. Exclude tests, seeds, snapshots and ephemeral models (ephemeral never
   appear). Note seeds and snapshots in their own columns.
3. If runs exceed a cap, sample (for example every 4th run per job) and scale up; show the
   sampling rate.
4. Attribute models built per job, per model and per day; plus run frequency and average duration.
5. **Reconcile** with dbt Cloud's own count (the account usage view, the project home page's
   monthly model builds, or each job's Insights tab) for the same window:
   within about 10%. If it only reconciles when CI or another environment is included, those runs
   count on this plan: say so and include them in the ranking.

## dbt Cloud specifics for the core waste classes

- Overlapping selectors: fix with `--exclude` or one job owning the shared models. Use
  `sources.json` `max_loaded_at` for source change times.
- Unchanged-model rebuilds: dbt Cloud's state-aware runs or source-freshness gating
  (`source_status:fresher+`).
- Retries: use `dbt retry` / rerun from failure.

## Change path

- **dbt project changes** (selectors, incremental configs, deprecations): a dbt repo branch or
  draft PR after approval.
- **Orchestra-triggered jobs:** schedule and `steps_override` changes are Orchestra YAML diffs
  (`parameters.job_parameters` JSON string) through the core's approve → `validate_pipeline` →
  `update_pipeline` step, or a PR for git-backed pipelines.
- **dbt Cloud job settings** (native schedule, commands, threads, deactivation): drafted only, as a
  before/after diff, and handed to `audit-integration-task-configuration` (its dbt-cloud
  reference), which owns the approved native-schedule change.
- Orchestra's own SAO applies to dbt Core only. Don't recommend it for dbt Cloud jobs unless the
  user is considering migration; then hand off to `orchestra-dbt-cloud-to-dbt-core`.

## Gotchas

- dbt State / state-aware orchestration on Fusion skips unchanged models; it is in preview and
  depends on the plan.
- The job **Insights** tab and the **Model performance** page show similar views; cite them so
  users can check the numbers.
- Discovery API data can lag during incidents; cross-check with artifacts.
- **Jobs triggered by Orchestra with `steps_override`:** the commands that ran differ from the job
  definition. Use the run steps (or the Orchestra task's `job_parameters`), not the job settings,
  when working out what a job builds.
