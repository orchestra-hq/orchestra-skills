---
name: account-health-check
description: >
  Audit an Orchestra workspace for best practices — git control, secret/env
  hygiene, alerting coverage, security (SSO/RBAC), metadata/lineage, repeated
  tasks (MetaEngine), auto-fix agents, hybrid-deployment fit, broken references, 
  unused pipelines and connections, and credential permissions — and emit a
  scored report with concrete, doc-linked recommendations.
---

A **read-only** audit through the Orchestra MCP. Gather, don't change. Narrate briefly like a data engineer. End with a score, a scorecard and prioritised recommendations, each with a docs link.

**Never reproduce a secret value.** A credential finding cites only the location (pipeline → task → key, or environment → variable name) and says it holds a literal secret. Never copy the value, or any fragment of it — not even a masked prefix — into notes, the report or chat. The same goes for any other field whose contents are sensitive.

## 0. Access and scope

This skill assumes the Orchestra MCP is connected (`list_pipelines`, `get_pipeline`, `list_task_runs`, …). If it isn't, say so and stop: point the user at the [MCP setup docs](https://docs.getorchestra.io/docs/mcp).

Before gathering, decide which checks the connected tools can run. If a tool a check needs is missing (e.g. no single-pipeline read, so no definitions), say so upfront and mark those checks **Not assessed** — never pass or fail a check on data you didn't gather. The same applies when you sample pipelines or the 7-day metadata window hides something.

## 1. Inventory the pipelines

`list_pipelines` (MCP) or `GET /pipelines`. For each, capture `name`, `id/alias`, `storageProvider`, and the env(s) it runs in. Then read each definition:
- **Git-backed** (`storageProvider: GITHUB`): read the YAML from the repo (`orchestra/*.yml`).
- **Orchestra-backed**: get the definition from the MCP/API.

Also fetch the workspace's lookup lists once and keep ids and names from each: `list_environments` (with variables, where your credential can see them), `list_integration_connections`, the agent list, and the `list_pipelines` result you already have (ids, aliases, last-run and last-updated timestamps). Checks I–L use them.

You'll run the checks below against the full set of definitions.

## 2. Checks

For each, state coverage as `N/total pipelines` and give the fix + doc link.

### A. Git control
**Rule:** every pipeline should be git-backed (`storageProvider: GITHUB`).
If any are Orchestra-backed, recommend moving them to git for version control, PRs, CI, and so the fix/triage skills can hotfix them. → [Git Control](https://docs.getorchestra.io/docs/git-control-and-ci-cd/git-control)

### B. No plain-text secrets or hardcoded ids
**Rule:** no secret may appear as a literal anywhere in a pipeline definition, and `connection:` and credential-bearing params should reference `${{ ENV.VAR }}` (or a named connection), never hardcoded ids or account names.
Scan every string in every definition — task params, inline scripts and commands, sensor checks, alert destinations, inputs and input sets — not just `connection:`. Flag:
- values under keys that name a secret (`password`, `token`, `secret`, `api_key`, `private_key`, `pat`, `*_SECRET`, `*_TOKEN`, `*_PASSWORD`);
- values that look like one whatever the key: private-key blocks, `Bearer …`, connection strings with embedded credentials (`scheme://user:pass@host`), webhook URLs carrying a token, known key prefixes (`AKIA…`, `ghp_…`, `xox…`, `sk-…`);
- literal connection ids or account names where an `${{ ENV.* }}` reference would do.
Report file, task and key only — never the value. For a secret already in git, say that removing it is not enough: it must be rotated. → [Connections & Credential Management](https://docs.getorchestra.io/docs/core-concepts/tasks/connections)

### C. Alerting coverage
**Rule:** every pipeline has an `alerts:` block firing on failure (and ideally `RUNNING_TIMEOUT`) to a real destination (Slack/Teams/PagerDuty/email). The target is all of them, not most.
Name every pipeline with **no** alerts, with alerts that don't cover `FAILED`, or whose only destination doesn't resolve (see check I). Paused pipelines count separately — report them, but don't let them hide an unalerted live one. A silent failure is the worst failure.```yaml
alerts:
- name: On Failure
  statuses: [FAILED, RUNNING_TIMEOUT]
  destinations: [{ integration: SLACK, destination: '#data-alerts' }]
```
→ [Slack](https://docs.getorchestra.io/docs/core-concepts/alerting/slack) · [PagerDuty](https://docs.getorchestra.io/docs/core-concepts/alerting/pagerduty) · [Email](https://docs.getorchestra.io/docs/core-concepts/alerting/email) · [Datadog](https://docs.getorchestra.io/docs/core-concepts/alerting/datadog)

### D. Repeated tasks → MetaEngine
**Rule:** when a pipeline repeats near-identical tasks differing only by a parameter (e.g. many `FIVETRAN_SYNC_ALL` with different `connector_id`, or dbt runs per source), it should use a MetaEngine `matrix` (a "for-each") instead of copy-paste.
Detect: ≥3 tasks in one definition sharing `integration` + `integration_job` and differing only in one param. Recommend collapsing to a matrix — one definition, automatic per-item task IDs, controllable parallelism, inputs that can resolve from upstream outputs.
```yaml
matrix:
  inputs:
    connectors: [conn_1, conn_2, conn_3]
# reference as ${{ MATRIX.connectors }}
```
Where a matrix already exists, check it sets `max_parallel` on purpose — a matrix with none feeding a rate-limited integration (an API, a SaaS sync) will hit limits.
→ [MetaEngine Tasks](https://docs.getorchestra.io/docs/core-concepts/tasks/metaengine)

### E. Metadata / lineage enabled (dbt, dbt Cloud, Coalesce)
**Rule:** transformation tasks should emit metadata so Orchestra builds lineage and data assets.
- **dbt Core**: confirm `manifest.json` + `run_results.json` artifacts are produced/uploaded (and state orchestration where used). Without them there's no lineage.
- **dbt Cloud jobs** and **Coalesce jobs**: confirm metadata collection is enabled on the integration/connection.
Flag any transform task with metadata off and recommend enabling it — lineage, column-level impact, and the triage skills all depend on it. → [dbt metadata/artifacts](https://docs.getorchestra.io/docs/guides/dbt-core/gha-setup) · [Metadata API](https://docs.getorchestra.io/api/introduction)

### F. Security — SSO & RBAC
**Rule:** workspace should have SSO and RBAC configured (and consider IP restrictions).
This is account-level (not visible in pipeline YAML) — surface it as a standing recommendation: enforce SSO, assign least-privilege roles, scope connections per role. → [Security & Data Protection](https://docs.getorchestra.io/docs/deployment-options/security)

### G. Auto-fix AI agents
**Rule:** recommend setting up AI agents/agentic pipelines that can triage and auto-fix failures (the same flows as the `identify-pipeline-error` and `fix-pipeline-*` skills), so common breakages self-heal or arrive pre-diagnosed. → [AI Agent pipelines](https://docs.getorchestra.io/docs/core-concepts/pipelines/ai_agent) · [Templates](https://docs.getorchestra.io/docs/templates)

### H. Hybrid-deployment fit (Python-heavy workloads)
**Rule:** if the account runs a lot of Python compute, hybrid deployment (compute in the customer's own environment, control plane in Orchestra) is often better for cost, scale, and data-residency/security.
Measure it — pull recent `PYTHON` task runs with `list_task_runs` (pass `time_from`/`time_to`) and sum `completedAt - startedAt`; note count, frequency and max memory/cpu params.
If Python compute is a large/long share of runs (e.g. many long-running or high-memory tasks), recommend evaluating hybrid (and self-hosted tasks). Quantify in the report ("Python tasks = X runs, Y total minutes/week"). → [Hybrid Deployment](https://docs.getorchestra.io/docs/deployment-options/hybrid/) · [Architecture & Security](https://docs.getorchestra.io/docs/deployment-options/hybrid/architecture) · [Self-hosted Tasks](https://docs.getorchestra.io/docs/core-concepts/tasks/self-hosted-tasks/)

### I. Every reference resolves
**Rule:** anything in a definition that points at another object must resolve to something that exists in this workspace. A reference that resolves to nothing is a misconfiguration, not a preference — usually an id copied from another workspace when a pipeline was duplicated, or left behind when its target was deleted or renamed.

| Reference | Where it appears | Resolve against |
|---|---|---|
| Environment (name or id) | `schedule[].environment`, `sensors.*.environments` | `list_environments` |
| Pipeline (id or alias) | `trigger_events[].pipeline_id`, Orchestra trigger-pipeline and wait tasks, Orchestra pipeline sensor checks | `list_pipelines` |
| Task in another pipeline | task-level `trigger_events` | that pipeline's definition |
| Connection | task `connection`, sensor check `connection`, alert destination `connection_id` | `list_integration_connections` |
| Input set | `input_set` on schedules, sensors, trigger events and the webhook | the pipeline's own `input_sets` |
| Environment variable | any `${{ ENV.NAME }}` | the variables of every environment the pipeline runs in |
| Agent | Orchestra run-agent tasks | the agent list |

The table is the common cases, not the limit: treat any other field holding an id, alias or name of a workspace object the same way. Empty means "use the default" and is fine. A value that is itself a `${{ ... }}` expression can't be resolved statically — skip it, don't flag it.

Also flag references that resolve but can't work: a pipeline reference to a paused pipeline; a connection whose `allowedEnvironmentIds` excludes an environment the pipeline runs in; a variable defined in some of the pipeline's environments but not all.

Report each as pipeline, field, the unresolved value, and what it should point at if that is obvious. → [Environments](https://docs.getorchestra.io/docs/core-concepts/environments) · [Connections](https://docs.getorchestra.io/docs/core-concepts/tasks/connections) · [Sensors](https://docs.getorchestra.io/docs/core-concepts/triggers/sensors)

### J. Unused pipelines
**Rule:** a pipeline that has neither run nor been edited in the last 30 days is probably dead, and should be paused, archived or deleted.
From `list_pipelines`, take each pipeline's last-run and last-updated timestamps and flag those where both are older than 30 days, or that have never run. Split the list:
- **Unused and unpaused with a live trigger** (schedule, sensor, webhook or trigger event) — odd: it should be running and isn't. Look at why before calling it dead.
- **Unused with no trigger** — orphaned; nothing can start it but a person.
- **Unused and paused** — deliberate, lowest priority; ask whether it is still needed.
Before flagging, check nothing references it (check I's pipeline rows): a pipeline started only by another pipeline is used if its parent is. If run history further back than the metadata window isn't available and the list carries no last-run timestamp, say so and mark it Not assessed rather than guessing. → [Pipelines](https://docs.getorchestra.io/docs/core-concepts/pipelines)

### K. Unused connections
**Rule:** every connection should be used by something. An unused credential is attack surface with no benefit.
Build the set of connection ids in use: task `connection`, sensor check `connection`, alert destination `connection_id`, environment variables whose value is a connection, and connections attached to agents. Resolve `${{ ENV.* }}` references through the environment variables first, or every connection used that way looks unused. Then flag each connection in `list_integration_connections` that is not in the set. Flag separately connections used **only** by pipelines that check J calls unused. Recommend deleting the connection and revoking the credential at the source. → [Connections & Credential Management](https://docs.getorchestra.io/docs/core-concepts/tasks/connections)

### L. Over-permissioned credentials (where possible)
**Rule:** a connection's credential should hold only the grants its tasks need.
This needs sight of the grants in the source system, which Orchestra does not hold. Assess it only where you can read them — a way to query the warehouse or platform directly, or grant output the user provides — and otherwise mark it Not assessed and give the user the query to run (e.g. Snowflake `SHOW GRANTS TO ROLE <role>`, BigQuery IAM policy for the service account, Databricks `SHOW GRANTS`).
Where you can read them:
1. **Needs** — from the definitions and recent operations, list what each connection actually does: which databases/schemas/objects it reads and writes, which jobs it triggers.
2. **Has** — the grants on the role, user or service account behind the connection.
3. **Compare** — flag admin or owner roles (`ACCOUNTADMIN`, `SYSADMIN`, project Owner/Editor, workspace admin), write or DDL grants on a connection that only reads or only triggers jobs, account- or project-wide grants where one schema is used, and one powerful credential shared across dev and prod.
Reading grants is the only thing to run in the source system; never test a permission by trying it. Report the connection, what it needs, what it has beyond that, and the narrower role to move to. → [Security & Data Protection](https://docs.getorchestra.io/docs/deployment-options/security)

### M. Pipeline concurrency
**Rule:** a pipeline whose runs must not overlap sets `configuration.concurrency.max_active`, with an `on_limit` that matches what a delayed run is worth.
Flag frequently scheduled or sensor/webhook-triggered pipelines with no limit, or overlapping RUNNING windows in `list_pipeline_runs`. Flag too a limit left on the default `on_limit: SKIP` where each run carries distinct work: a blocked run is created as SKIPPED, not failed, so an event-driven pipeline silently loses that event's work. Recommend `QUEUE` where each trigger does distinct work, `QUEUE_LATEST` where only the latest state matters (and on frequent crons), `SKIP` only where a delayed run is redundant. Queued runs expire as SKIPPED after 24 hours, so a queue that's always full means the limit is too low. → [Pipeline runs](https://docs.getorchestra.io/docs/core-concepts/pipelines/pipeline-runs#what-happens-when-the-concurrency-limit-is-reached)

### N. One pipeline per process, parameterised
**Rule:** one pipeline per process, reused across environments, with variation in `${{ ENV.* }}`, `${{ inputs.* }}` and conditions rather than copies.
Flag near-duplicate pipelines differing only by an environment suffix (`_dev`, `_staging`, `_prod`) or one hardcoded value; environment-specific values (warehouse, schema) inline in task params; and hardcoded dates or parameters that should be inputs (e.g. for backfills). Recommend environment overlays and inputs; where the `merge-duplicate-pipelines` skill is installed, it does the merge. → [Environments](https://docs.getorchestra.io/docs/core-concepts/environments) · [Inputs](https://docs.getorchestra.io/docs/core-concepts/variables/inputs)

### O. Environments
**Rule:** at least a dev and a prod environment (plus staging where CI/CD runs), differing in their connections, not in orchestration logic.
From `list_environments`, flag a workspace with only one. → [Environments](https://docs.getorchestra.io/docs/core-concepts/environments)

### P. Webhook alert destinations
**Rule:** webhook destinations use authentication (Basic, Bearer or Custom Header) over `https://`.
Flag `No Authentication`, and any `http://` base URL — Orchestra won't redirect `https://` down to `http://`, so that endpoint never gets the alert. A saved webhook connection proves nothing: Orchestra doesn't call the URL until an alert fires, so a connection that isn't `Failed` may never have delivered. Ask whether a real alert has ever landed there. → [Webhook alerts](https://docs.getorchestra.io/docs/core-concepts/alerting/webhook)

### Q. Stale assets
**Rule:** assets are maintained by work Orchestra runs.
From `list_assets`, report the share of assets with no operation in the last 7 days (confirm with `list_operations`), as a % of all assets; note if you only saw one page. Recommend bringing the work behind them under a pipeline. → [Assets](https://docs.getorchestra.io/docs/core-concepts/assets)

### R. Other helpful checks (opportunistic)
- **Schedules & timezones**: pipelines with no schedule and no webhook/trigger may be orphaned; cron should be Quartz 6-field.
- **No-PR / direct-to-main**: git-backed pipelines without CI (Slim CI) — point to the `orchestra-dbt-slim-ci-setup` skill.
- **Reliability**: from `list_task_runs`, flag tasks with a high recent failure rate or frequent timeouts (candidates for retries/compute bump).
- **Approval gates** on production-writing/destructive steps.
- **Nesting**: chains of triggered pipelines more than one level deep (from check I's pipeline references) → flatten with MetaEngine or single-layer triggers.
- **Sensors over cron**: high-frequency crons, or many runs in `list_pipeline_runs` that do no work, where a sensor would fit.
- **Branch conditions**: where pipelines branch, a condition on an upstream status should allow `SKIPPED` as well as `SUCCEEDED`.
- **Skipped refreshes**: dbt running every day with no weekend skip and no state orchestration.

## 3. Severity

- **Critical** — a literal secret anywhere in a pipeline definition, whatever the environment. Treat it as exposed: it must be rotated.
- **High** — security or data-loss risk, or a clear reliability hazard: unresolved references, production pipelines not git-backed, no failure alerting on live pipelines, admin-level credentials, missing or wrong concurrency (M).
- **Medium** — cost, maintainability or governance drift: repeated tasks instead of MetaEngine, metadata off, unused connections, unused pipelines still scheduled, duplicated pipelines (N), insecure webhooks (P).
- **Low** — polish: opportunistic checks (R), idle paused pipelines, hybrid fit, environments (O), stale assets (Q).

Calibrate to impact; don't bury a Critical or High under a pile of Lows.

## 4. Score

Compute it the same way every time:
1. Take each check you assessed. Exclude manual and **Not assessed** checks entirely — neither numerator nor denominator.
2. Weight by severity: Critical and High 5, Medium 3, Low 1.
3. Credit: pass = full weight, partial = half, fail = 0. A check fails once however many pipelines it hits.
4. **Score** = round(100 × Σcredit ÷ Σweight).
5. **Coverage** = assessed ÷ assessable checks. Report it next to the score; if it's low (e.g. no definitions read), label the score **Provisional**.

Bands: **90–100** 🟢 Excellent · **75–89** 🟢 Healthy · **60–74** 🟡 Needs attention · **40–59** 🟠 At risk · **0–39** 🔴 Critical.

## 5. Report

Lead with the score, then the scorecard, then prioritised actions, then the manual checks.

```
## Orchestra Account Health — <workspace>  (<date>)
Score: <NN>/100 — <band>  (<a>/<b> checks assessed; Provisional if low coverage)

| Check                       | Status | Coverage      |
|-----------------------------|--------|---------------|
| Git control                 | 🟢/🟡/🔴 | 8/10 git-backed |
| Secrets & hardcoded ids     |        | 2 pipelines hardcode ids |
| Alerting coverage           |        | 6/10 have failure alerts |
| MetaEngine for repeats      |        | 3 pipelines repeat tasks |
| Metadata/lineage enabled    |        | dbt ✓, Coalesce ✗ |
| SSO & RBAC                  |        | recommend |
| Auto-fix agents             |        | not set up |
| Hybrid fit (Python load)    |        | Python = N runs / M min/wk |
| References resolve          |        | 5 unresolved (4 environments, 1 pipeline) |
| Unused pipelines            |        | 7 idle > 30 days (2 still scheduled) |
| Unused connections          |        | 3 referenced by nothing |
| Credential permissions      |        | 1 admin role / not assessed |
| Concurrency                 |        | 2 event-driven pipelines on SKIP |
| One pipeline per process    |        | 3 per-environment copies |
| Environments                |        | dev + prod |
| Webhook destinations        |        | 1 unauthenticated |
| Stale assets                |        | 18% idle > 7 days |

### Top recommendations (priority order)
1. **<severity>** — <highest-impact gap>: <one line> → <doc link>
2. ...

### Check manually (not visible to the MCP)
- [ ] Access roles and RBAC/SSO assignments
- [ ] IP restrictions
- [ ] API-key rotation
- [ ] Secrets-manager backend
- [ ] Production connections use dedicated service accounts, not personal users
- [ ] People's MCP clients, CLI and scripts use their own user API keys, not a shared workspace key (workspace-key actions aren't in the audit trail)
- [ ] Orchestra IPs allow-listed on sources, or private connections
- [ ] Source tools (Fivetran, Airbyte, …) actually paused at the source for paused pipelines
```

Sort recommendations by risk/impact: leaked secrets and unresolved references first, then silent-failure alerting and over-permissioned credentials, then unused pipelines and connections. Offer to action the fixable ones (e.g. add `alerts:` blocks, convert to MetaEngine, swap hardcoded ids for `${{ ENV.* }}`) via the relevant skill — but only on request; this skill itself only reports.

## Notes
- Read-only: never edit pipelines, connections, or settings during the audit.
- Mind the 7-day metadata window and pagination; batch `list_*` calls.
- SSO/RBAC/hybrid are account-level — recommend with links rather than trying to detect from YAML.