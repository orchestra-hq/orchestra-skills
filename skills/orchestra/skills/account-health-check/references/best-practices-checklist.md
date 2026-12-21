# Orchestra best-practices checklist (review rubric)

The rubric for `account-health-check`. Each check states what good looks like, the MCP signal
that detects a violation, a default severity, and the doc path to cite (prefix with the docs host,
e.g. `https://docs.getorchestra.io`). Severities are defaults — adjust to real impact and the
user's maturity. `[MANUAL]` marks checks the MCP can't see; surface those under **Manual
verification** instead of asserting pass/fail.

Detection runs against data from Step 2: `list_pipelines` (inventory + `storageProvider` + schedule),
`get_pipeline` (full definition), `list_pipeline_runs`/`list_task_runs`/`list_operations` (runtime),
`list_assets` (governance), `list_monitors`/`get_incident_settings` (incident routing).
Match field names on concept, not one spelling (`max_active`/`maxActive`,
`set_outputs`/`setOutputs`, `task_groups`/`taskGroups`).

## Contents

1. Pipeline design and structure
2. Environments and promotion
3. Version control, Git and CI/CD
4. Connections and credentials
5. Alerting and observability
6. Security and access control
7. Performance and cost
8. Account-review quick checklist

---

## 1. Pipeline design and structure

**1.1 One pipeline per process, not per environment** — *Medium*
Good: a single pipeline reused across environments. Signal: in `list_pipelines`, near-duplicate
names/aliases differing only by an environment suffix (`_staging`/`_prod`/`_dev`, `-uat`), or many
pipelines with near-identical task structure in `get_pipeline`. → Consolidate to one pipeline with
environment overlays. Docs: `/docs/core-concepts/pipelines`, `/docs/core-concepts/environments`.

**1.2 Use Task Groups for dependency wiring** — *Low*
Good: downstream tasks `depends_on` a task group, not every individual ingestion task. Signal: in
`get_pipeline`, a task with a long `depends_on` list naming many sibling tasks instead of one group.
→ Group related work; depend on the group. Docs: `/docs/core-concepts/tasks/task-groups`.

**1.3 MetaEngine instead of duplicated tasks/pipelines** — *Medium*
Good: a `matrix` block where the same work runs over many inputs (tables, files, customers, dates).
Signal: repeated tasks in one pipeline that differ only by a parameter value, or sibling pipelines
that differ only by such a value, with no `matrix`. → Convert to a MetaEngine matrix; give each
matrix input an object with a unique `id` key for stable child IDs. Docs:
`/docs/core-concepts/tasks/metaengine`.

**1.4 Control matrix parallelism deliberately** — *Low*
Good: matrix pipelines set `max_parallel` (or run sequentially for rate-limited APIs) and choose
Task Group `Parallel`/`Sequential` on purpose. Signal: a `matrix` with no `max_parallel` feeding a
known rate-limited integration. → Set concurrency at both levels. Docs:
`/docs/core-concepts/tasks/metaengine`.

**1.5 Branch on task status, not custom callables** — *Low*
Good: branching uses `condition` referencing `tasks['id'].status`, `task_groups['id'].all().status`,
inputs, or `format_date(...)`. Signal: branching via bespoke Python callables where a status
condition would do; or conditions that ignore a possible `SKIPPED` upstream (use
`... in ['SUCCEEDED','SKIPPED']`). → Use the branching UI / `condition`. Docs:
`/docs/core-concepts/pipelines/branching`, `/docs/core-concepts/pipelines/conditional-expressions`.

**1.6 Keep nesting shallow** — *Low*
Good: MetaEngine over chained child pipelines; at most one layer of triggered pipelines; pipeline
triggers for linear `A → B → C`. Signal: chains of triggered pipelines more than one level deep.
→ Flatten with the MetaEngine / single-layer triggers. Docs: `/docs/core-concepts/triggers/pipeline`.

**1.7 Orchestrate in Orchestra, run compute where it belongs** — *Low*
Good: heavy compute runs in Snowflake/Databricks/containers; failures fixed at source then
**Rerun from Failed**. Signal: inline Python doing heavy data crunching that belongs in the
warehouse. → Push compute down. Docs:
`/docs/core-concepts/pipelines/running-and-retrying-pipelines`.

**1.8 Set pipeline concurrency where overlap is undesirable** — *High*
Good: `configuration.concurrency.max_active` (a.k.a. `maxActive`) is set on pipelines where
overlapping runs would corrupt data or double-spend compute, with an `on_limit` that matches what
a delayed run is worth. Signal: a frequently scheduled or sensor-triggered pipeline with no
concurrency limit; or `list_pipeline_runs` showing overlapping RUNNING windows. Second signal: a
limit set but left on the default `on_limit: SKIP` where the dropped runs mattered — event-driven
pipelines (sensor/webhook) silently losing a run per event, or a cron pipeline whose SKIPPED runs
mean the refresh simply didn't happen. Orchestra never cancels in-progress runs to make room; the
limit and its queue are scoped per pipeline + environment (+ Git branch). → Set `max_active`, then
`on_limit: QUEUE` where each trigger does distinct work, `QUEUE_LATEST` where only the latest state
matters (and on frequent crons, to avoid an unbounded backlog), leaving `SKIP` where a delayed run
is genuinely redundant. Queued runs expire as SKIPPED after 24 hours, so a queue that is always
full is under-provisioned rather than fixed. Docs:
`/docs/core-concepts/pipelines/pipeline-runs#what-happens-when-the-concurrency-limit-is-reached`.

**1.9 Prefer inputs/env vars/conditionals over duplication** — *Medium*
Good: variation handled with `${{ inputs.* }}`, `${{ ENV.* }}`, and conditional expressions. Signal:
duplicated pipelines/tasks that differ only by a hardcoded dimension. → Parameterise. Docs:
`/docs/core-concepts/variables/inputs`, `/docs/core-concepts/variables/environment-variables`.

**1.10 Unique task and task-group IDs** — *High*
Good: every task ID and task-group ID is unique. Signal: duplicate IDs in `get_pipeline` (these can
produce a pipeline that runs but 404s in the editor). → Rename to unique IDs. Docs:
`/docs/core-concepts/pipelines/schema`, `/docs/faq`.

**1.11 Metadata/lineage enabled on transformation tasks** — *Medium* `[MANUAL]` (partial)
Good: dbt Core tasks produce/upload `manifest.json` + `run_results.json`; dbt Cloud and Coalesce jobs
have metadata collection enabled on their integration/connection. Signal: `get_pipeline` shows a
`DBT_CORE_EXECUTE` task with artifact upload / state orchestration off — that part is visible; whether
a dbt Cloud/Coalesce connection has metadata collection enabled lives on the integration itself, so
flag that half for manual confirmation. → Enable metadata collection; lineage, column-level impact,
and the `fix-pipeline-*`/`triage-orchestra-pipeline` skills all depend on it. Docs:
`/docs/guides/dbt-core/gha-setup`, `/docs/api`.

## 2. Environments and promotion

**2.1 Don't run one pipeline per environment** — *Medium*
Good: task params and connections reference `${{ ENV.VARIABLE_NAME }}` with the **same** variable
names across every environment. Signal: same as 1.1, plus hardcoded environment-specific values
(warehouse names, schemas) inline in task params instead of `${{ ENV.* }}`. → Use environment
overlays. Docs: `/docs/core-concepts/environments`.

**2.2 Run at least dev + prod (+ staging for CI/CD)** — *Low* `[MANUAL]`
Good: differences live in data-store connections, not orchestration logic. Environment list isn't
fully exposed by MCP — flag for manual check, but note inline hardcoded environment differences if
you see them. Docs: `/docs/core-concepts/tasks/connections`.

**2.3 Use inputs for run-time parameters** — *Low*
Good: backfill dates etc. come from `${{ inputs.* }}`, fixed at run start and passed downstream via
task outputs (not mutated mid-run). Signal: hardcoded dates/params that clearly should be inputs.
→ Add pipeline inputs; combine with the matrix to fan out backfills. Docs:
`/docs/core-concepts/variables/inputs`.

**2.4 Don't assume duplicate tool instances per environment** — *Low* `[MANUAL]`
Good: avoid dual Fivetran/etc. accounts that double cost; keep at least a test data area. Not
visible to MCP — flag for manual check.

## 3. Version control, Git and CI/CD

**3.1 Production pipelines are Git-backed** — *High*
Good: production pipelines have a Git `storageProvider` (`GITHUB`/`GITLAB`/`BITBUCKET`/`ADO`).
Signal: `list_pipelines` shows `storageProvider: ORCHESTRA` (UI-only) on production-bound pipelines.
→ Download YAML, commit it, work on a branch, register via CLI/API. Docs:
`/docs/git-control-and-ci-cd/git-control`.

**3.2 Stable alias for register/update** — *Medium*
Good: pipelines updated via `PUT /pipelines/{alias}` / `orchestra pipeline update` with a stable alias.
Signal: duplicate pipelines that look like repeated `import`/`POST` of the same definition (same
name, multiple entries). → Use one alias. Docs: `/docs/git-control-and-ci-cd/orchestra-cli`.

**3.3 Validate before deploy** — *Medium* `[MANUAL]`
Good: CI runs `orchestra-cli pipeline validate` / `POST /pipelines/schema` and the JSON Schema is wired into
the IDE. CI config isn't visible to MCP — flag for manual check; recommend if pipelines are Git-backed
but you can't confirm validation. Docs: `/docs/git-control-and-ci-cd/ci-cd/validation`.

**3.4 Standard promotion flow** — *Medium* `[MANUAL]`
Good: validate YAML → run `staging` on PR branches → run `production` on merge to default branch.
Scheduled/cron production runs use the default-branch file. Flag for manual check (CI lives in the
repo). Docs: `/docs/git-control-and-ci-cd/ci-cd/`, `/docs/git-control-and-ci-cd/ci-cd/github_actions`.

**3.5 dbt Slim CI: one parametrised production pipeline** — *Medium*
Good: one production pipeline with parametrised `dbt_command` / `dbt_branch` inputs, not a separate
CI-only pipeline. Signal: a distinct "CI" dbt pipeline alongside the production dbt pipeline. →
Parametrise the production pipeline; rely on `latest_production` artifacts. (Slim CI does **not**
require `use_state_orchestration`.) Docs: `/docs/git-control-and-ci-cd/ci-cd/dbt_ci_cd`.

## 4. Connections and credentials

**4.1 One connection per integration per environment, reused** — *Low*
Good: tasks reference shared connections; multiple credentials per integration only for least
privilege / dev-test isolation. Signal: many ad-hoc connections for the same integration+environment.
→ Consolidate. Docs: `/docs/core-concepts/tasks/connections`.

**4.2 Dedicated service accounts for production** — *Medium* `[MANUAL]`
Good: scheduled runs use locked-down service accounts, never a root/personal user. Connection
identities aren't fully exposed — flag for manual check. Docs:
`/docs/guides/configuration/aws-authentication`.

**4.3 Secrets in a secrets manager, never in task parameters** — *High*
Good: secrets come from integration credentials or a key vault (AWS Secrets Manager / Azure Key
Vault). Signal: in `get_pipeline`, **any literal value in a credential-bearing param** — connection
strings, account/tenant ids, usernames, API keys, tokens, or passwords — that isn't `${{ ENV.* }}`
or a connection ref. Pattern matches (long high-entropy strings, `sk-`, `AKIA`, `xoxb-`,
`postgres://user:pass@`) are a high-confidence subset, not the whole check — don't let their absence
wave through a hardcoded id or account name that's just as inappropriate inline. When in doubt about
whether a literal is sensitive, flag it rather than pass it. → Move to a secrets manager/credential.
High severity — call out the exact task and key **name** only; never record or report the value
itself (not even a fragment). Docs: `/docs/integrations/aws_secrets_manager`.

**4.4 Avoid plain-text env vars for sensitive values** — *High*
Good: sensitive values use integration credentials or a key vault; env vars are for non-sensitive
config only (they display in clear text). Signal: env-var names suggesting secrets (`*_KEY`,
`*_SECRET`, `*_TOKEN`, `*_PASSWORD`, `*_PAT`) used as plain-text environment variables, especially in
inline Python tasks. → Use a key vault / credential. Flag by env-var **name** only — never copy the
value into notes or the report. Docs: `/docs/guides/configuration/running-python`.

**4.5 Let Orchestra own the schedule** — *Medium* `[MANUAL]` (partial)
Good: source tools (Airbyte, Stitch, Hightouch, Fivetran) set to manual/paused and triggered from
Orchestra, one task per integration job. Signal (partial): source-tool tasks exist in pipelines (good)
— but whether the source itself is paused is set at the source tool, so flag for manual confirmation.
Docs: `/docs/core-concepts/tasks/connections`.

**4.6 Whitelist Orchestra IPs / use private connections** — *Low* `[MANUAL]`
Network config isn't visible to MCP — flag for manual check. Docs: `/docs/deployment-options`.

## 5. Alerting and observability

**5.1 Granular alerts at the right level** — *High* (if production has none)
Good: pipelines/tasks/sensors have alerts on specific statuses (`FAILED`, `WARNING`, `SUCCEEDED`,
`SKIPPED`, `CANCELLED`; sensors support `FAILED` only). Signal: in `get_pipeline`, production
pipelines with no `alerts` block, or alerts on every status (fatigue). → Add targeted alerts. High if
production has no failure alerting; Medium for fatigue/over-alerting. Docs:
`/docs/core-concepts/alerting`.

**5.2 Alerts defined in YAML (`AlertModel`)** — *Medium*
Good: alerts live in the pipeline YAML so they're version-controlled. Signal: a Git-backed pipeline
whose definition has no `alerts` block yet the user relies on alerting (likely configured in UI). →
Move alerts into YAML. Docs: `/docs/core-concepts/alerting`.

**5.3 Route by domain and severity** — *Low*
Good: per domain, a "heartbeat" channel for completions and a "failures" channel for incidents;
routed per environment via `${{ ENV.<var> }}`. Signal: all alerts to one channel, or hardcoded
channels instead of `${{ ENV.* }}`. → Split routing. Docs: `/docs/core-concepts/alerting`.

**5.4 Secure webhook alert endpoints** — *Medium*
Good: webhook destinations use Basic/Bearer/Custom Header auth, over an `https://` base URL.
Signal: webhook alert destination with `No Authentication`, or a base URL on `http://` — Orchestra
won't redirect an `https://` request down to `http://`, so that endpoint never receives the alert.
→ Add auth, move the endpoint to HTTPS. A saved webhook connection is **not** evidence the endpoint
works: Orchestra saves these without calling the URL and only requests it when an alert fires, so
don't read a connection that isn't `Failed` as a reachable destination — an account can hold a
webhook destination that has never successfully delivered anything. Where it matters, ask whether a
real alert has ever landed there. Docs: `/docs/core-concepts/alerting`,
`/docs/core-concepts/alerting/webhook`.

**5.5 Enable `set_outputs` only when needed** — *Low*
Good: `set_outputs` off unless an output is consumed downstream (off by default to avoid storing
sensitive data; 5 MB/run limit). Signal: `set_outputs: true` on tasks whose outputs nothing
references. → Disable where unused. Docs: `/docs/core-concepts/tasks/setting-outputs`.

**5.6 Stale assets are a governance signal** — *Low*
Good: assets have Orchestra operations within ~7 days. Signal: `list_assets` entries with no
operation in 7+ days (confirm via `list_operations`). → Bring under a pipeline. Where the work
genuinely runs outside Orchestra and only the metadata is wanted, recommend a scheduled Python
collector (see 5.7) — not scheduled asset collection, which has been removed. Docs:
`/docs/core-concepts/assets`.

**5.7 Not relying on scheduled asset collection** — *Medium* `[MANUAL]`
Scheduled asset collection (Asset runs) was removed from Orchestra on **26 October 2026**, so a
workspace that leaned on it for asset coverage has already lost it — this is a gap that is live
now, not a deadline to plan around, and the assets it covered have been going stale since. Scope
the finding before raising it: automatic collection is unaffected — every task Orchestra runs (a dbt
Core or dbt Cloud job, a Snowflake or BigQuery query, a Databricks job) still creates the assets it
touches and keeps their last-updated time, operations, tests and health current. Only assets that
nothing in Orchestra runs against lose their collection, so a workspace whose assets all sit behind
tasks has nothing to migrate. Asset configurations aren't exposed by the MCP: `list_assets` shows
the assets, not what collected them, so treat a warehouse whose assets keep refreshing with no
Orchestra operation behind them as a prompt to ask, not as a finding. → Two replacements, both
writing through the same public asset API; which one fits depends on whether the metadata is wanted
on a schedule:

- **The Python asset-collection template**, where collection should stay scheduled: a scheduled
  `PYTHON` task reads tables, views and lineage from Snowflake, BigQuery or Databricks and writes
  them through the asset API. Being an ordinary pipeline it gets the same scheduling, alerting,
  retries and logs as the rest of the workspace, and the script is the user's to narrow to the
  databases and schemas they care about or to add metadata only they hold, such as owners or
  business context. It matches on the same `externalId`, so it updates the assets an Asset run
  already created instead of duplicating them — point the Python connection's linked warehouse
  connection at the same connection the old configuration used.
- **An Orchestra agent**, where the metadata is only needed occasionally: an agent reads and writes
  assets through that same API on demand, so an agent investigating a stale table or fixing a
  failed pipeline can refresh just the assets involved rather than waiting for a scheduled run that
  fetches everything whether or not it changed.

Docs: https://docs.getorchestra.io/docs/core-concepts/assets,
https://docs.getorchestra.io/docs/templates/asset-collection,
https://docs.getorchestra.io/docs/ai-agents/overview.

**5.8 A dbt workspace has a monitor that groups by lineage** — *Medium*
Good: workspaces running dbt have a monitor matching the dbt Core / dbt Cloud integrations with
**Operation failures only** on and **Group by** set to downstream dbt models — one incident per
broken model plus failures up to two levels downstream of it, instead of one incident for
everything a dbt task broke. The dbt job's own task-level failures (parse errors) are deliberately
left out of that monitor and fall through to Orchestra's own grouping. **Operation failures only**
can't be used on its own: it narrows the other Events fields, so the monitor still needs at least
one pipeline, asset, integration, connection or external-event label (here, the dbt integration). Signal: `list_monitors`
shows dbt integrations claimed only by a monitor grouping by task or pipeline, or no monitor
claiming them at all, while `list_task_runs` shows dbt tasks running. → Add the recommended dbt
monitor. Caveat to state when recommending it: lineage comes from previous runs, so newly added
models or changed dependencies may not group accurately yet. Docs:
`/docs/core-concepts/incidents/monitors`.

**5.9 Monitors route to a destination and name someone** — *Medium*
Good: each monitor sets an assignee, and subscribers where more than one person needs telling —
both are mentioned in the incident's Slack alerts, and either can be a Slack-only user who is
notified without being able to open the incident in Orchestra. Monitors that claim external events
also set their own alert destinations, since external events have no pipeline whose destinations
they could inherit. Signal: `list_monitors` entries with no assignee and no subscribers, or an
external-event monitor with no destinations (its incidents alert nobody). → Set an owner, and
destinations where there is no pipeline behind the events. Note while reviewing: a monitor grouping
by asset or by downstream dbt models puts one task run's failures on several incidents, and each
incident alerts separately, so check the alert budget in `get_incident_settings` is sized for that
rather than reading the extra alerts as misconfiguration. Also worth raising where a monitor
names one person: `subscribers` accepts Slack **user groups** as well as emails, written as
Slack's own mention (`!subteam^S0A6R0YDZKP`, at most 20 entries in the list). A group is tagged
in the Slack alert's subscribers line and its membership is managed in Slack, so coverage
survives someone leaving the team with no change to the monitor — the better recommendation
than adding three more individuals. Two caveats to pass on: a group added to a monitor only
reaches incidents that monitor opens afterwards, not ones already open, and Orchestra checks
only the format of the mention, not that the group exists, so a mistyped ID silently tags
nobody while the alert still sends. Non-Slack destinations ignore groups. Where the workspace
runs dbt and the models already record ownership, raise the alternative rather than only the
missing assignee: a monitor can take its assignee from the failing model's `meta.owner`, its
subscribers from `team_owner` plus `subscribers`, and its Slack channel from `channel`, so
ownership is maintained in the dbt project instead of per monitor. Through the API that is
`assigneeSource`, `subscribersSource` and `alerts.destinationsSource` set to `dbt_meta` rather
than `orchestra`, so a monitor reading as empty in `list_monitors` may be routing from meta and
not misconfigured at all -- check the sources before flagging it. Two conditions decide whether
that routing does anything, and both are worth checking on a monitor that already has it on,
not only on one being recommended it. First, **Group by**: the model that opens an
incident sets its assignee and subscribers, so grouping by **Task** puts the whole task on one
incident owned by whichever model failed first, and per-model ownership never reaches anyone --
group by **Asset**, or **Downstream dbt models** where knock-on failures belong together.
Second, the per-model Slack message as each model fails comes from a failure alert on the **dbt
task**; with no task-level alert the incidents get only the run-level one, so owners are
recorded on the incident but nobody is tagged in their own channel. A monitor with meta routing
on, grouping by task, and no task alert is the common version of this -- it reads as configured
and behaves like the fixed-assignee monitor it replaced. Only dbt failures have a model behind
them, so a monitor that also claims other events still needs its own values for those.
Docs: `/docs/core-concepts/incidents/monitors`,
`/docs/core-concepts/incidents/alerts`, `/docs/core-concepts/incidents/route-from-dbt-meta`.

**5.10 Auto-resolve on success is on, and read with its timing in mind** — *Low*
Good: **Auto-resolve incidents on success** enabled in incident settings, so an incident closes
itself once what failed has recovered instead of being closed by hand. It applies to every
incident, including ones a monitor raised. Signal: `get_incident_settings` shows it off while
`list_incidents` shows a backlog of open incidents whose resources are succeeding again. →
Turn it on. Two things to hold while reviewing, so neither reads as a fault: **every** operation
and asset on the incident has to have recovered, so an incident grouped across many assets (5.8,
5.9) stays open until the last one does; and Orchestra checks for auto-resolution periodically
rather than after each successful run, so an incident still open shortly after the recovering run
is expected, not a broken setting. Docs: `/docs/core-concepts/incidents`.

**5.11 Warnings raise incidents where someone acts on them** — *Low*
Good: warnings that need acting on reach an incident, and ones that don't stay out. Two settings
decide this. The workspace's **Raise incidents for warnings**, in the **Scope** section of incident
settings, lets warnings open and join incidents at all. Each monitor then has its own **Raise
incidents for warnings**, which is **Workspace setting** by default and can be set **On** or
**Off** to override the workspace for the warnings that monitor claims. Signal: `get_incident_settings`
shows warnings excluded workspace-wide while the workspace runs dbt tests that warn rather than
fail, or `list_monitors` shows a monitor overriding to **On** with no owner or destination behind
it (5.9), so its warning incidents alert nobody. → Use the monitor-level override rather than the
workspace switch when only some warnings matter: leave the workspace setting off and turn the one
dbt-test monitor **On**, instead of turning warnings on everywhere and then filtering. Read an
override as deliberate: a monitor set **Off** against a workspace that raises warnings is usually a
noisy source someone muted on purpose, not drift. Docs:
`/docs/core-concepts/incidents/monitors`, `/docs/core-concepts/incidents`.

## 6. Security and access control

All `[MANUAL]` — RBAC, workspace, API-key, IP, and deployment settings aren't exposed by the MCP.
List these under **Manual verification**; recommend based on what the user reports.

**6.1 Roles assigned deliberately** `[MANUAL]` — Admins/Editors/Maintainers/Operators/Viewers and
custom groups scoped to least privilege. Docs: `/docs/organisation-settings/Role-based-access-control`.
**6.2 Workspaces isolated; tokens clearly named** `[MANUAL]` — no cross-workspace resources; token
names like `ORCHESTRA_WORKSPACENAME_TOKEN`. Docs: `/docs/organisation-settings/workspaces`.
**6.3 API keys in a secrets manager and rotated** `[MANUAL]` — rotate workspace keys via Workspace
Settings; workspace keys never expire, so rotation is entirely a matter of policy. User API keys
expire on a chosen 30/90/365-day term and have no rotate action — replace one by creating a new key,
moving tooling across, then deleting the old. Docs: `/docs/organisation-settings/api-keys`.
**6.4 IP restrictions (CIDR), include current network** `[MANUAL]` — Docs:
`/docs/organisation-settings/ip-restrictions`.
**6.5 Deployment model fits requirements** `[MANUAL]` — SaaS / hybrid / private connections. Docs:
`/docs/deployment-options`.
**6.6 Human-run tooling uses user API keys, not workspace keys** `[MANUAL]` — MCP clients, the
Orchestra CLI and local scripts should authenticate with the operator's own user API key, so each
action runs with that person's permissions and is attributed to them in the audit trail (shown as
**via API key** with the key id). Actions taken with a workspace API key are not recorded in the
audit trail at all, so a workspace key handed round a team erases who did what. Keep workspace keys
for CI/CD, webhooks and shared automation, which must survive a person leaving. Flag a shared
workspace key pasted into personal MCP configs as a governance gap, not just a hygiene one. Docs:
`/docs/organisation-settings/user-api-keys`, `/docs/organisation-settings/audit-trail`.

## 7. Performance and cost

**7.1 Trigger on readiness with sensors, not over-scheduled cron** — *Medium*
Good: sensors with sensible `timeout_mins` and status checks; **Check latest** on the Orchestra
pipeline sensor for mismatched cadences. Signal: high-frequency cron schedules where a sensor fits,
or `list_pipeline_runs` showing many runs that do no work. → Switch to sensors. Docs:
`/docs/core-concepts/triggers/sensors`.

**7.2 `LIMIT` on SQL sensor checks; file prefix for object-store sensors** — *Low*
Good: SQL sensor checks add `LIMIT` when result data isn't needed downstream; S3/ADLS sensors use a
file prefix on large buckets. Signal: SQL sensor check query with no `LIMIT`; object-store sensor
with no prefix. → Add them. Docs: `/docs/core-concepts/triggers/sensors`.

**7.3 Skip unnecessary refreshes** — *Low*
Good: skip weekend dbt runs (extended Monday lookback); dbt Core state orchestration to skip
unchanged models. Signal: daily-7-day cron on dbt with no weekend handling or state orchestration.
→ Add skipping. (When using state orchestration, never share physical tables across environments —
state is keyed by fully-qualified table name.) Docs: `/docs/guides/reduce-dbt-costs`,
`/docs/guides/dbt-core-state-management`.

**7.4 Cancel redundant task runs** — *Low*
Good: redundant runs cancelled where the integration supports it. Signal: `list_pipeline_runs`
overlaps wasting warehouse compute. → Cancel / set concurrency. Docs:
`/docs/core-concepts/pipelines/pipeline-runs`.

**7.5 Batch programmatic backfills** — *Low* `[MANUAL]`
Good: backfills use the run-multiple-pipelines approach (one token/workspace, rate-limit handling),
not ad-hoc loops. Not directly visible — flag if the user mentions backfill scripts. Docs:
`/docs/guides/run-multiple-pipelines`.

**7.6 Hybrid deployment fit for Python-heavy workloads** — *Low* `[MANUAL]` (partial)
Good: accounts running a large or long-running share of Python compute evaluate hybrid deployment
(compute in the customer's own environment, control plane in Orchestra) for cost, scale, and
data-residency/security. Signal: sum recent `PYTHON` task-run durations — `list_task_runs` /
`GET /task_runs?integration=PYTHON&page_size=200&time_from=<ISO>&time_to=<ISO>`, summing
`completedAt - startedAt` and noting count, frequency, and max memory/cpu params. → If Python compute
is a large/long share of runs, quantify it in the report (e.g. "Python tasks = X runs, Y total
minutes/week") and recommend evaluating hybrid deployment and self-hosted tasks. Docs:
`/docs/deployment-options/hybrid/`, `/docs/deployment-options/hybrid/architecture`,
`/docs/core-concepts/tasks/self-hosted-tasks/`.

## 8. AI, agents and MCP — *Low* `[MANUAL]` (partial)

**Recommend setting up an auto-fix/triage flow.** This is a standing recommendation, not a
conditional one — unless the user confirms one is already in place, recommend the
`identify-pipeline-error` → `fix-pipeline-dbt-task`/`fix-pipeline-python-task`/
`fix-orchestra-pipeline` and `triage-orchestra-pipeline` skills in this plugin (or an equivalent
agentic pipeline), so common breakages self-heal or arrive pre-diagnosed. Surface this in **Fix
first** if the account has nothing like it. Docs: `/docs/mcp`, `/docs/ai_agents`.

Other guidance if relevant: start from agentic workflow templates, use the Pipeline AI Agent
iteratively (beta — review before publishing), add human-in-the-loop approvals
(`ORCHESTRA APPROVAL` tasks) for production-affecting steps, and connect one MCP per workspace.
Signal you *can* see: production-affecting agent/LLM tasks with no `APPROVAL` gate — this one is an
actual finding, not just advisory. Docs: `/docs/integrations/orchestra/approval`,
`/docs/core-concepts/pipelines/ai_agent`.

---

## Account-review quick checklist

A scan of the eight conventions that matter most — score each ✅ pass / ⚠️ partial / ❌ fail / —
not assessed. Don't render this list verbatim in the report (the per-area scorecard and findings
table already cover it); use it to drive the **Account health score** (see SKILL.md → Scoring
method): severity-weight each assessed check (High 5 / Medium 3 / Low 1), credit pass=full,
partial=half, fail=0, and score = 100 × Σcredit ÷ Σweight over assessed checks only (`[MANUAL]` and
not-assessed excluded).

1. One pipeline reused across environments, not one per environment. *(1.1, 2.1)*
2. Repeated tasks consolidated into a MetaEngine matrix. *(1.3)*
3. Production pipelines Git-backed and deployed through CI/CD with validation. *(3.1, 3.3, 3.4)*
4. Secrets in a secrets manager or integration credentials, never plain-text vars/params. *(4.3, 4.4)*
5. Granular alerts defined in YAML and routed per domain and environment. *(5.1, 5.2, 5.3)*
6. Pipeline concurrency set where overlapping runs are undesirable. *(1.8)*
7. RBAC roles and groups scoped to least privilege. *(6.1)* `[MANUAL]`
8. Source-tool schedules paused so Orchestra owns orchestration. *(4.5)* `[MANUAL]`
