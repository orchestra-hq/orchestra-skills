# Agent guide — orchestra-skills

This repository is documentation and workflow instructions for AI agents, not an application runtime. It is distributed as a plugin marketplace with two independently-installable plugins, both listed in the manifests at the repo root (`.claude-plugin/marketplace.json`, `.cursor-plugin/marketplace.json`):

- **`orchestra`** (`skills/orchestra/`) — diagnose/fix/triage pipeline runs, author pipeline YAML, dbt Slim CI, data-quality tests, account health.
- **`migrate-to-orchestra`** (`skills/migrate-to-orchestra/`) — convert pipelines from another orchestrator (Dagster, Prefect, and Airflow) into Orchestra pipeline YAML.

Each plugin is a single source of truth for its own skills — no generated copies. Shared Orchestra pipeline/schema material lives under `skills/orchestra/references/orchestra/`, inside the `orchestra` plugin bundle; `migrate-to-orchestra` skills should link to it for schema/validation rules rather than re-deriving their own copy, to avoid two sources of truth drifting apart.

## Choose a skill first

| User intent | Skill | Path |
|-------------|-------|------|
| Author or edit a pipeline (YAML or OML) | `edit-orchestra-pipeline` | `skills/orchestra/skills/edit-orchestra-pipeline/SKILL.md` |
| **Fix anything in a pipeline (entry point)** — identify the failing task and cause, then route | `identify-pipeline-error` | `skills/orchestra/skills/identify-pipeline-error/SKILL.md` |
| Fix a dbt task already identified as a dbt code/config issue | `fix-pipeline-dbt-task` | `skills/orchestra/skills/fix-pipeline-dbt-task/SKILL.md` |
| Fix a Python task already identified as a code/dependency/schema issue | `fix-pipeline-python-task` | `skills/orchestra/skills/fix-pipeline-python-task/SKILL.md` |
| Fix an Orchestra-platform/config issue (or repo code fix with no dedicated skill); plain retries | `fix-orchestra-pipeline` | `skills/orchestra/skills/fix-orchestra-pipeline/SKILL.md` |
| Prepare a fix on a branch, validate, summarize, and stop for approval | `identify-pipeline-error` (Review before merge) | `skills/orchestra/skills/identify-pipeline-error/SKILL.md` |
| Downstream symptom with no obvious pipeline error | `identify-pipeline-error` (Nothing failed, but the output is wrong) | same |
| Set up dbt Slim CI in Orchestra on an existing production pipeline | `orchestra-dbt-slim-ci-setup` | `skills/orchestra/skills/orchestra-dbt-slim-ci-setup/SKILL.md` |

Read the full `SKILL.md` for the matching skill before changing pipelines, opening pull requests, or calling external APIs.

### Migrating from another orchestrator

Apply `dagster-definitions-to-orchestra` (Dagster), `prefect-flow-structure-to-orchestra` (Prefect), or `airflow-dag-structure-to-orchestra` (Airflow) first for any whole-job/whole-flow/whole-DAG conversion — each establishes the pipeline root (`schedule`, `configuration`, `inputs`) that every task-level skill below builds on. All 52 skills (17 Dagster, 17 Prefect, 18 Airflow) live under `skills/migrate-to-orchestra/skills/` and are listed in the [README's Migrate to Orchestra section](README.md#migrate-to-orchestra); they reference each other by bare skill name (e.g. `dagster-alerts-to-orchestra`, `prefect-alerts-to-orchestra`, `airflow-alerts-to-orchestra`) since they sit as flat siblings, same as the `orchestra` plugin's skills.

`migrate-to-orchestra` is intentionally left out of `.tessl-plugin/plugin.json` for now (not yet published via Tessl) — don't add its skill paths there or widen `tessl-skill-checks.yml`'s path filters until that changes.

## Reference index

Skill `SKILL.md` files reference shared docs with paths relative to the skill folder (`../../references/orchestra/...`, which resolves to the plugin's `references/orchestra/`). From the repository root, use `skills/orchestra/references/orchestra/`.

| Topic | File |
|-------|------|
| Index | `skills/orchestra/references/orchestra/README.md` |
| YAML authoring schema & validation | `pipeline/yaml-authoring.md` |
| Pipeline pattern examples | `pipeline/examples.md` |
| Failure classification | `pipeline/diagnosis-patterns.md` |
| Remediation actions | `pipeline/remediation-playbooks.md` |
| Past fixes and failure profile | `pipeline/knowledge-store.md` |
| MCP tool names and arguments | `mcp/tools-quick-ref.md` |
| Composite triage tools to reach for first | `mcp/tools-quick-ref.md` → Reach for these first |

## Operating rules

1. **MCP** — Use Orchestra MCP for all operations: listing runs, task runs, logs, artifacts, operations, retries, and reading a pipeline's full definition. Reach for the composite tools (`whats_broken`, `diagnose`, `pipeline_context`) before assembling the same answer from the granular ones — they pre-join the endpoints and page internally, so a triage question costs one call instead of five or six. The Orchestra MCP server is assumed connected.
2. **Parse input early** — Orchestra UI URLs, bare UUIDs, pipeline aliases, pasted errors, and alert text are all valid entry points; the fix skill documents extraction rules.
3. **Evidence before theory** — Prefer `list_task_run_logs`, `download_task_run_log`, artifacts, and `list_operations` over guessing from status fields alone.
4. **Learning is optional** — Recording fixes is deferred to the calling client's persistent memory; never commit workspace-specific fix history. Add only generic, reusable patterns to `pipeline/diagnosis-patterns.md`.
5. **Merge gate** — `identify-pipeline-error` and the `fix-*` skills must not merge to the default branch without explicit user approval (`merge`, `yes`, `approve`, and similar).

## Repository layout

```text
.claude-plugin/
  marketplace.json          # Claude Code marketplace → lists both plugins
.cursor-plugin/
  marketplace.json          # Cursor marketplace → same
skills/
  orchestra/                # plugin bundle: fix/author/audit Orchestra pipelines
    .claude-plugin/plugin.json
    .cursor-plugin/plugin.json
    hooks/                  # PostToolUse pipeline YAML validation
    skills/
      identify-pipeline-error/          # diagnose & fix
      fix-pipeline-dbt-task/
      fix-pipeline-python-task/
      fix-orchestra-pipeline/
      edit-orchestra-pipeline/        # author & maintain
      merge-duplicate-pipelines/
      build-data-reconciliation-pipeline/
      setup-incident-slack-summary/
      account-health-check/             # account health & governance
      orchestra-dbt-slim-ci-setup/      # dbt state-aware orchestration
      configure-dbt-source-freshness/
      configure-dbt-build-after/
      write-snowflake-dq-tests/         # data-quality testing
      write-bigquery-dq-tests/
      write-clickhouse-dq-tests/
      write-databricks-dq-tests/
    references/
      orchestra/            # shared docs, bundled with the plugin
        README.md
        pipeline/
        mcp/
        schemas/
  migrate-to-orchestra/      # plugin bundle: convert other orchestrators to Orchestra
    .claude-plugin/plugin.json
    .cursor-plugin/plugin.json
    skills/
      dagster-definitions-to-orchestra/  # apply first — pipeline root
      dagster-connections-to-orchestra/
      dagster-alerts-to-orchestra/
      dagster-sensors-to-orchestra/
      dagster-cross-job-to-orchestra/
      dagster-branching-to-orchestra/
      dagster-asset-checks-to-orchestra/
      dagster-io-managers-to-orchestra/
      dagster-shell-ssh-to-orchestra/
      dbt-core-dagster-to-orchestra/     # integration/task conversion
      python-dagster-to-orchestra/
      slack-dagster-to-orchestra/
      tableau-dagster-to-orchestra/
      powerbi-dagster-to-orchestra/
      fivetran-dagster-to-orchestra/
      airbyte-cloud-dagster-to-orchestra/
      airbyte-server-dagster-to-orchestra/
      prefect-flow-structure-to-orchestra/  # apply first — pipeline root
      prefect-connections-to-orchestra/
      prefect-alerts-to-orchestra/
      prefect-automations-to-orchestra/
      prefect-cross-flow-to-orchestra/
      prefect-conditions-to-orchestra/
      prefect-testing-to-orchestra/
      prefect-data-passing-to-orchestra/
      prefect-secrets-to-orchestra/
      dbt-core-prefect-to-orchestra/     # integration/task conversion
      python-prefect-to-orchestra/
      slack-prefect-to-orchestra/
      tableau-prefect-to-orchestra/
      powerbi-prefect-to-orchestra/
      fivetran-prefect-to-orchestra/
      airbyte-cloud-prefect-to-orchestra/
      airbyte-server-prefect-to-orchestra/
      airflow-dag-structure-to-orchestra/  # apply first — pipeline root
      airflow-connections-to-orchestra/
      airflow-alerts-to-orchestra/
      airflow-sensors-to-orchestra/
      airflow-cross-dag-to-orchestra/
      airflow-conditions-to-orchestra/
      airflow-testing-to-orchestra/
      airflow-xcoms-to-orchestra/
      airflow-dynamic-task-mapping-to-orchestra/
      airflow-bash-ssh-to-orchestra/
      dbt-core-airflow-to-orchestra/     # integration/task conversion
      python-airflow-to-orchestra/
      slack-airflow-to-orchestra/
      tableau-airflow-to-orchestra/
      powerbi-airflow-to-orchestra/
      fivetran-airflow-to-orchestra/
      airbyte-cloud-airflow-to-orchestra/
      airbyte-server-airflow-to-orchestra/
AGENTS.md
README.md
```

## Editing this repository

- **Don't edit a skill listed in `.synced-skills.json`.** The Orchestra team maintains those skills outside this repo and syncs them in, so a change made here would be lost. Open an issue describing the change instead. `validate-skills.yml` fails any PR where a listed folder no longer matches its recorded git tree hash; never edit a hash by hand. Every other skill is edited here, as below.
- Change skill workflows directly in `skills/<plugin>/skills/*/SKILL.md` — each plugin is a single skill tree, no generation step. Write skills client-agnostically: describe a capability ("if your client can schedule a wake-up…") rather than naming a specific tool.
- Change shared playbooks and tool notes under `skills/orchestra/references/orchestra/`. This is the canonical Orchestra pipeline schema/validation source for **both** plugins — if a migration skill needs schema detail (enum values, parameter models), point it here instead of copying a table into `skills/migrate-to-orchestra/`.
- Adding a skill to an existing plugin: create `skills/<plugin>/skills/<name>/SKILL.md`; it is exposed automatically (no manifest edit needed). Bump the `version` in that plugin's `.claude-plugin/plugin.json` and `.cursor-plugin/plugin.json`. Also add the skill's path to the `skills` array in `.tessl-plugin/plugin.json` and bump its `version` — `tessl-publish.yml` no longer auto-bumps this on every push (see PR #27), so it needs the same manual bump as the other two manifests. Three CI checks guard this now: `validate-skills.yml`'s "registered in the Tessl manifest" check enforces every `skills/orchestra` skill has an entry in `.tessl-plugin/plugin.json` *except* an explicit `NOT_YET_IN_TESSL` allowlist in that workflow — `databricks-cost-audit` and `databricks-cost-drivers` are on it (not ready to publish yet); add a skill there only as a deliberate decision, mirroring `migrate-to-orchestra` below. `tessl-skill-checks.yml`'s "Check Tessl version bump" job separately fails any PR that touches Tessl-published content (`skills/orchestra/skills`, `skills/orchestra/references/orchestra`, `README.md`, `tessl.json`, `.tesslignore`) without moving `.tessl-plugin/plugin.json`'s `version` forward — this is what previously surfaced only as a `tessl plugin publish` failure on merge (PR #39, and again in #42) rather than at PR review time. `validate-skills.yml`'s "Check every plugin's manifest version was bumped" job generalises the same idea to every plugin's `.claude-plugin/plugin.json` and `.cursor-plugin/plugin.json`: if a PR touches anything under `skills/<plugin>/` (skills, hooks, or references), both of that plugin's manifests must show a version strictly greater than on the PR base, or the PR fails. All three checks compare against the **PR base**, so one bump covers a whole PR however many commits it takes — when adding to an already-open PR (a rolling `docs-sync/*` sync branch, say), raise the bump already on the branch to the right level rather than bumping again on each push, or the diff ends up walking a version several patches forward for one change set (PR #53 reached 1.10.6 that way).
- Adding a new source orchestrator to `migrate-to-orchestra`: add `skills/migrate-to-orchestra/skills/<orchestrator>-*-to-orchestra/` following the existing naming convention (Dagster, Prefect, and Airflow are all covered now) — no new plugin or marketplace entry needed, one plugin covers all source orchestrators. When a name from one orchestrator's skill set doesn't exist for another (e.g. Dagster's original `connections-setup-guide` had no Prefect equivalent to reuse, and Airflow's imported `airflow-connections-to-orchestra` deferred to that same Dagster skill for its actual connection-type table until expanded to stand alone), author or complete an orchestrator-specific skill rather than repurposing another orchestrator's skill or its vocabulary — keeps triggering and terminology accurate per source project.
- Adding a genuinely new plugin (a different product surface entirely): create `skills/<new-plugin>/` with its own `.claude-plugin/plugin.json` + `.cursor-plugin/plugin.json`, then add it to the `plugins` array in both root marketplace manifests — `validate-skills.yml`'s "every skill exposed by a plugin" check will fail until both are done.
- Hooks live in `skills/<plugin>/hooks/`, registered in that plugin's `hooks/hooks.json`. They are for enforcing what a skill cannot be relied on to remember — a deterministic local event with a cheap, verifiable check. Anything needing a judgement call about *when* to run belongs in a skill instead, since hooks block the agent loop and fire on every matching event. A hook must fail open: never block an edit because a network call failed, a token was stale, or a dependency was missing.
- Keep user-facing overview in `README.md` and agent routing in this file.
- Never commit secrets or workspace-specific credentials.

## Out of scope

This repo does not ship the Orchestra MCP server implementation, customer pipeline YAML, or integration credentials. Clone [orchestra-mcp](https://github.com/orchestra-hq/orchestra-mcp) and configure MCP separately.
