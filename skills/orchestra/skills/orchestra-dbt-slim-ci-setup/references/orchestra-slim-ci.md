# Orchestra Slim CI — reference index

Consolidated pointers for **orchestra-dbt-slim-ci-setup**. Detail lives in sibling files under `references/` and `templates/`.

## Documentation URLs

| Topic | URL |
|-------|-----|
| Set up dbt Slim CI and CD with Orchestra | https://docs.getorchestra.io/docs/git-control-and-ci-cd/ci-cd/dbt_ci_cd#set-up-dbt-slim-ci-and-cd-with-orchestra |
| `latest_production` artifacts, scoped per dbt Core task | https://docs.getorchestra.io/docs/git-control-and-ci-cd/ci-cd/dbt_ci_cd#dbt-artifacts-latest_production |
| GitHub Actions + run-pipeline | https://docs.getorchestra.io/docs/git-control-and-ci-cd/ci-cd/github_actions |
| dbt Core execute task parameters | https://docs.getorchestra.io/docs/integrations/dbt_core/dbt_core_execute |
| Pipeline inputs | https://docs.getorchestra.io/docs/core-concepts/variables/inputs |
| dbt Core in Orchestra (Git, profiles) | https://docs.getorchestra.io/docs/guides/dbt-core/orchestra-setup |
| Running dbt v2 in Orchestra (`dbt-oss`, command flags) | https://docs.getorchestra.io/docs/guides/dbt-core/orchestra-setup#running-dbt-v2-in-orchestra |
| `dbt clone` vs `--defer` only in CI | https://docs.getorchestra.io/docs/git-control-and-ci-cd/ci-cd/dbt_ci_cd#step-4-choose-what-to-build-in-ci |
| `--defer` for development workflows | https://docs.getorchestra.io/docs/git-control-and-ci-cd/ci-cd/dbt_ci_cd#use-defer-for-development-workflows |
| Drop the CI schema on PR close (clean-up pipeline) | https://docs.getorchestra.io/docs/git-control-and-ci-cd/ci-cd/dbt_ci_cd#step-7-drop-the-ci-schema-when-the-pull-request-closes |
| Pipeline YAML schema | https://docs.getorchestra.io/docs/core-concepts/pipelines/schema |

## Skill files

| File | Purpose |
|------|---------|
| [inputs-matrix.md](inputs-matrix.md) | Must-have / discoverable / manual inputs |
| [audit-existing-setup.md](audit-existing-setup.md) | Find earlier attempts, gap table, consolidation plan |
| [retrofit-checklist.md](retrofit-checklist.md) | Pipeline inventory, YAML patches, `dbt clone` vs `--defer` only, concurrency |
| [mcp-playbook.md](../../../references/orchestra/mcp-playbook.md) | Documentation + Orchestra MCP sequence |
| [completion-report.md](completion-report.md) | Report template and troubleshooting |

## Templates

| File | Purpose |
|------|---------|
| [../templates/pipeline-inputs-snippet.yml](../templates/pipeline-inputs-snippet.yml) | Pipeline inputs + dbt task parameters |
| [../templates/pipeline-ci-cleanup.yml](../templates/pipeline-ci-cleanup.yml) | Second, unscheduled pipeline that drops `ci_<PR number>` — kept off the production dbt task so its runs never become `latest_production` |
| [../templates/github-dbt-slim-ci.yml](../templates/github-dbt-slim-ci.yml) | GHA workflow: PR Slim CI, deploy on merge, CI schema clean-up |
| [../templates/github-dbt-slim-ci-incremental.yml](../templates/github-dbt-slim-ci-incremental.yml) | Incremental variant, both strategies: `dbt clone` + `modified_incremental` selector, or `--defer` only; `--favor-state`; when `--defer` is still needed after the clone |
| [../templates/dbt/generate_schema_name.sql](../templates/dbt/generate_schema_name.sql) | Per-PR `ci_<PR number>` schema routing |
| [../templates/dbt/drop_ci_schema.sql](../templates/dbt/drop_ci_schema.sql) | Drop the PR's CI schema on close; refuses to run on any target but `ci` |
| [../templates/dbt/selectors.yml](../templates/dbt/selectors.yml) | `modified_incremental` selector |

## Architecture (one pipeline, one dbt task)

`latest_production` is seeded per **dbt Core task** from that task's own last successful default-branch run, so the CI run below must go through the production `DBT_CORE_EXECUTE` task — a CI-only pipeline or a second CI task starts with empty state.

The schema clean-up is the deliberate exception: it runs on its own pipeline and task, because any successful default-branch run of the production task — whatever environment or command — replaces that task's `latest_production`.

```mermaid
flowchart LR
  subgraph gitCI [GitCI]
    PR[PR_or_push]
    GHA[GitHubActions_run_pipeline]
  end
  subgraph orch [Orchestra]
    Pipe[Production_dbt_pipeline]
    State[latest_production_artifacts]
    Task[DBT_CORE_EXECUTE_task]
  end
  subgraph dbt [dbt]
    Branch[PR_branch_code]
    Slim["build_s_state_modified_defer"]
  end
  PR --> GHA
  GHA -->|"runInputs_dbt_branch_dbt_command_env"| Pipe
  Pipe --> State
  State --> Task
  GHA --> Branch
  Branch --> Task
  Task --> Slim
```

## Companion

Post-setup CI failures: **identify-pipeline-error** ([SKILL.md](../../identify-pipeline-error/SKILL.md)) first, then **fix-pipeline-dbt-task** ([SKILL.md](../../fix-pipeline-dbt-task/SKILL.md)) for dbt code/config fixes (do not merge into this skill).
