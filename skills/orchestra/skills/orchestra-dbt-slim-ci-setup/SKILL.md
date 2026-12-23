---
name: orchestra-dbt-slim-ci-setup
description: Retrofits dbt Slim CI onto an existing Orchestra production dbt pipeline using latest_production, state:modified+, and --defer, with GitHub Actions run-pipeline as the primary CI trigger. Audits the account for earlier or partial attempts first and proposes consolidation. Use when setting up Orchestra Slim CI, dbt CI/CD in Orchestra, run-pipeline for dbt, or latest_production defer state in a dbt repo or from outside it, or when auditing, fixing, or consolidating an existing dbt CI setup.
---

# Orchestra dbt Slim CI setup

Retrofit **Slim CI** onto an **existing production dbt Orchestra pipeline** (one pipeline for prod and CI). Generate or patch repo artifacts, validate pipeline YAML, and leave a verification checklist. Do not assume warehouse or Git connections can be created via API.

## When to use

- User asks to set up Slim CI, dbt CI/CD in Orchestra, or `run-pipeline` for dbt PR checks.
- User asks what is missing from, or how to clean up, an existing dbt CI setup.
- Workspace is a dbt repo **or** user supplies dbt repo paths and pipeline YAML location.
- Default scope: **retrofit** an existing production pipeline and reuse its **production dbt Core task**; do not create a CI-only pipeline *or a second dbt Core task for CI* — artifact history is per task (see Guardrails).

## Companion skill

After setup, failed PR checks or pipeline runs: start with **identify-pipeline-error** ([SKILL.md](../identify-pipeline-error/SKILL.md)) to find the failing task and cause; it routes dbt code/config issues to **fix-pipeline-dbt-task** ([SKILL.md](../fix-pipeline-dbt-task/SKILL.md)). Do not merge debug steps into this skill.

## Workflow

1. **Collect inputs** — Follow [references/inputs-matrix.md](references/inputs-matrix.md). Ask for must-haves; discover from repo when in a dbt project. Pipeline and task ids can come from the step 4 audit.
2. **Detect context** — In dbt repo: read `dbt_project.yml`, `profiles.yml`, `orchestra/`, `.github/workflows/`. Outside: require repo URL, pipeline YAML path, and where GHA lives.
3. **Load Orchestra docs** — Follow [references/orchestra/mcp-playbook.md](../../references/orchestra/mcp-playbook.md) (Orchestra Documentation MCP, then Orchestra MCP).
4. **Check for earlier attempts** — Depth follows the ask ([references/audit-existing-setup.md](references/audit-existing-setup.md)):
   - **Implement** (user names a pipeline and asks to set up Slim CI): quick conflict check only. No conflicts → carry on to step 5 without stopping. Conflicts → name them in a line each and ask only about those; the retrofit itself doesn't wait on the answer unless the conflict is the same pipeline.
   - **Audit** (user asks what's missing, to clean up or consolidate, or names no pipeline): full sweep, gap table and numbered fix plan, then stop for approval. Later steps run only for approved gaps; nothing to fix → skip to step 12.
5. **Inventory pipeline** — Read the keeper pipeline's YAML. Checklist: [references/retrofit-checklist.md](references/retrofit-checklist.md).
6. **Patch pipeline YAML** — Minimal changes from [templates/pipeline-inputs-snippet.yml](templates/pipeline-inputs-snippet.yml): `dbt_branch`, `dbt_command` (default = current prod command incl. `--target ${{ ENV.DBT_TARGET }}`), optional `dbt_ci_schema_suffix` passed to the task as `DBT_CI_SCHEMA_SUFFIX`, and `max_active: ${{ ENV.DBT_PIPELINE_CONCURRENCY }}` + `on_limit: ${{ ENV.DBT_PIPELINE_ON_LIMIT }}` so CI can run PRs in parallel while prod stays at 1 and merge-triggered deploys queue instead of being skipped. Git-backed: commit YAML; do not use `update_pipeline`. Orchestra-backed only: `validate_pipeline` then `create_pipeline` / `update_pipeline`.
7. **Orchestra environments** — CI and prod environments (names case-sensitive) with `DBT_TARGET` (`ci` / `prod`), `DBT_PIPELINE_CONCURRENCY` (e.g. `5` / `1`) and `DBT_PIPELINE_ON_LIMIT` (`QUEUE_LATEST` / `QUEUE`; flag the cross-PR skip in [references/retrofit-checklist.md](references/retrofit-checklist.md) before setting `QUEUE_LATEST`). Manual unless the environment MCP tools are available and the user approves.
8. **dbt project** — `ci` target alongside `prod` in the Orchestra dbt connection's `profiles.yml` (its `schema` is the per-PR prefix, e.g. `ci` → `ci_123`). Add or merge [templates/dbt/generate_schema_name.sql](templates/dbt/generate_schema_name.sql) and [templates/dbt/drop_ci_schema.sql](templates/dbt/drop_ci_schema.sql) into `macros/`; if the project already overrides `generate_schema_name`, add only the `ci` branch. `drop_ci_schema` raises on any target but `ci`, so it cannot drop production if it is ever run with the wrong target — if the project already has a copy predating that check, add the `target.name` guard to it (rename the target in both macros together). Projects with incremental models: add [templates/dbt/selectors.yml](templates/dbt/selectors.yml). Bootstrap `latest_production` for **that same dbt task** (one successful run of it on the dbt repo default branch).
9. **Clean-up pipeline** — Create the second, unscheduled pipeline from [templates/pipeline-ci-cleanup.yml](templates/pipeline-ci-cleanup.yml): one dbt Core task running `dbt run-operation drop_ci_schema --target ci`, reusing the production task's dbt connection, `package_manager` and `python_version`, taking `dbt_ci_schema_suffix` as its only input and setting no `branch`. It must not run through the production dbt task (see Guardrails). Same storage-provider rules as step 6.
10. **GitHub Actions** — Add or patch [templates/github-dbt-slim-ci.yml](templates/github-dbt-slim-ci.yml): PR job (CI env, `cancel_on_exit: true`, PR number as `dbt_ci_schema_suffix`), deploy job on merge (prod env, `dbt_branch: main`), and clean-up job on close pointing at the **clean-up** pipeline id with no `task_ids`, `dbt_command` or `dbt_branch`. Pin `orchestra-hq/run-pipeline@v1.7.0`+ (`cancel_on_exit` needs it). Add the `concurrency` block with `cancel-in-progress: true`: GitHub does not cancel a PR's previous workflow run by default, and `cancel_on_exit` only cancels the Orchestra run once the GitHub job itself is cancelled — without both, a superseded run keeps building into the same CI schema as the new one. Incremental models: swap in the `dbt_command` values from [templates/github-dbt-slim-ci-incremental.yml](templates/github-dbt-slim-ci-incremental.yml), after agreeing with the user whether CI starts from a `dbt clone` of production or from `--defer` alone — the two differ in test fidelity, run time, what `ci_<PR number>` ends up holding and what the `ci` role must reach ([references/retrofit-checklist.md](references/retrofit-checklist.md)). Add `--favor-state` so a reverted model on a long-lived PR branch is read from production rather than from a stale CI relation. Ask how merges should deploy (rebuild modified, full refresh, or leave to the schedule) before keeping the deploy job. Separate pipeline repo: Action `branch` = pipeline YAML branch; `dbt_branch` only in `run_inputs`.
11. **Secrets checklist** — `ORCHESTRA_API_KEY` secret; both pipeline ids as secrets or repo variables (`vars.ORCHESTRA_DBT_PIPELINE_ID` and `vars.ORCHESTRA_DBT_CLEAN_UP_PIPELINE_ID`). Warehouse creds stay in the Orchestra dbt connection, so GitHub never needs them — including for schema clean-up. Make `ORCHESTRA_API_KEY` a **read-and-write [service account](https://docs.getorchestra.io/docs/organisation-settings/service-accounts) key**, not a personal user key: a user key dies with its owner's access, and Slim CI then blocks every PR for a reason nobody will look for in dbt. Service account keys expire after 30, 90 or 365 days, so tell the user the expiry they picked and that CI fails on authentication when it lapses. Fall back to the workspace **standard** API key if the account isn't on Scale Up or Enterprise ([GitHub Actions](https://docs.getorchestra.io/docs/git-control-and-ci-cd/ci-cd/github_actions)).
12. **Validate** — `validate_pipeline` when definition available; `dbt parse` when possible. `start_pipeline` with Slim `runInputs` only with user approval.
13. **Report** — Use [references/completion-report.md](references/completion-report.md).

## Guardrails

- Slim CI runs the **same dbt Core task** as production. Artifact history is scoped per dbt Core task, not per pipeline: a CI-only pipeline *or* a second CI task in the same pipeline starts with its own empty `latest_production` and never inherits production's. Split only if the user accepts separate artifact history and seeding it with a successful default-branch run of that task.
- **The schema clean-up is the one exception, and must be its own pipeline.** Any successful run of the production dbt task on the dbt repo's default branch becomes that task's `latest_production`, whatever Orchestra environment or dbt command it ran — the environment and the command make no difference. A clean-up run through that task publishes a manifest pointing every model at the `ci_<PR number>` schema it has just dropped, so the next PR's `--defer` fails until production next succeeds; the same manifest also describes the newest code on `main` as already built, so `state:modified+` skips changes a failed deploy never built. Keep the clean-up in the separate pipeline from step 9, which has its own artifact history. For the same reason, never run the production task on the default branch with `--target ci`.
- Never pause, delete, or repoint an existing pipeline or workflow without a per-item yes. Multi-pipeline consolidation goes to **merge-duplicate-pipelines**.
- Check the project's dbt major version before writing `dbt_command`. On dbt v2 (`dbt-oss>=2,<3` in `requirements.txt` / `pyproject.toml`) the command must use `--select` / `-s` — `--models`, `--model` and `-m` error out — and must not carry `--partial-parse`. The template default already uses `-s`; the risk is copying the project's existing prod command forward unchanged.
- A mid-migration split is fine: a dbt v2 manifest is readable by dbt Core 1.x, so `--defer --state latest_production` keeps working while prod and CI sit on different majors. Don't make the user finish a v2 upgrade before retrofitting Slim CI.
- A Hybrid dbt task (`compute_resource_id` set in its `parameters:`) whose Git server is reachable only from inside the user's network can't do Slim CI the usual way: Orchestra's control plane never reaches the repo, so no production manifest is loaded and `--defer --state latest_production` has nothing to compare `state:modified+` against. Retries also clone the branch head rather than the commit that failed. Check for this before retrofitting — if the Git server is private, say the mechanism doesn't apply rather than writing a CI job that silently builds everything, and treat a self-hosted-but-internet-reachable Git server (GitHub Enterprise Server, self-managed GitLab, both supported) as the fix to ask about. Docs: https://docs.getorchestra.io/docs/deployment-options/hybrid
- Do not implement manual S3 manifest export unless user rejects Orchestra `latest_production`.
- Do not commit API keys or connection secrets.
- Never point CI at the `prod` target or prod schemas; CI writes only to `ci_<PR number>`.
- Do not broaden scope to full pipeline authoring during retrofit.
- Git-backed vs Orchestra-backed determines commits vs MCP create/update.
- Cite Orchestra docs via MCP; treat any single repo as a pattern, not universal defaults.

## Out of scope

Non-GitHub CI (document `start_pipeline` MCP tool / CLI as follow-up), new warehouse/Git OAuth setup, Lightdash preview CI, auto-fixing failing Slim CI runs. CI runs register `ci_<PR number>` tables as Orchestra assets; mention that the user can delete them (assets API / MCP) but do not automate it.

## Doc index

| Topic | URL |
|-------|-----|
| CI/CD for dbt Core | https://docs.getorchestra.io/docs/git-control-and-ci-cd/ci-cd/dbt_ci_cd |
| `latest_production` artifacts (per dbt task) | https://docs.getorchestra.io/docs/git-control-and-ci-cd/ci-cd/dbt_ci_cd#dbt-artifacts-latest_production |
| GitHub Actions CI/CD | https://docs.getorchestra.io/docs/git-control-and-ci-cd/ci-cd/github_actions |
| `--defer` for development workflows | https://docs.getorchestra.io/docs/git-control-and-ci-cd/ci-cd/dbt_ci_cd#use-defer-for-development-workflows |
| Drop the CI schema on PR close (clean-up pipeline) | https://docs.getorchestra.io/docs/git-control-and-ci-cd/ci-cd/dbt_ci_cd#step-7-drop-the-ci-schema-when-the-pull-request-closes |
| dbt Core execute | https://docs.getorchestra.io/docs/integrations/dbt_core/dbt_core_execute |
| Pipeline inputs | https://docs.getorchestra.io/docs/core-concepts/variables/inputs |
| dbt Core in Orchestra | https://docs.getorchestra.io/docs/guides/dbt-core/orchestra-setup |
| Running dbt v2 in Orchestra | https://docs.getorchestra.io/docs/guides/dbt-core/orchestra-setup#running-dbt-v2-in-orchestra |

Full input matrix and MCP steps: [references/orchestra-slim-ci.md](references/orchestra-slim-ci.md).
