# Orchestra MCP — tools quick reference

Tool map for Orchestra pipeline skills (`identify-pipeline-error`, `fix-orchestra-pipeline`,
`edit-orchestra-pipeline`).
Use these Orchestra MCP tools for all operations.

## Reach for these first

Three composite tools each answer a whole triage question in one call, joining the
endpoints below and paging internally. Prefer them over hand-assembling the same answer
from the granular tools — that costs five or six round trips and the joining is on you.
The granular tools stay available for anything the composites do not cover.

### `whats_broken`
Arguments (both optional):
- `window_hours` (default 24; anything wider than 168 is clamped to 168, the widest the API serves)
- `environment` (environment name or ID)

Returns every FAILED and WARNING pipeline run in the window, each already joined to the
task runs that failed inside it, with `message`, `externalMessage`, `platformLink`,
duration-vs-baseline `anomalies`, and a lineage URL. Retried attempts are excluded.

Use for:
- "what's broken", "why did last night's run fail", any triage with no ID to start from
- a workspace-wide sweep before picking which failure to chase
- `truncated: true` means the digest is partial — narrow the window or the environment

Replaces: `list_pipeline_runs` → `list_task_runs` → group-by-run, done by hand.

### `diagnose`
Required arguments:
- `task_run_id`

Returns the task run's status and messages, its `taskParameters` and `runParameters`, the
statuses of the upstream tasks in `dependsOn`, the tail of its newest log, and its
artifact filenames. Task runs are queryable for 7 days only.

Use for:
- the deep dive on one failure, straight after `whats_broken`
- deciding whether you need the full log or an artifact at all

Replaces: `list_task_runs` → `list_task_run_logs` → `download_task_run_log` →
`list_task_run_artifacts`, done by hand. When the log tail comes back
`truncated: true`, follow up with `download_task_run_log`.

### `pipeline_context`
Required arguments:
- `pipeline_id_or_alias`

Returns the pipeline's metadata, its **full definition** (the YAML structure as JSON), the
integrations its tasks use, its recent run outcomes and the median duration of its
succeeded runs. Run history covers the last 7 days.

Use for:
- reading a pipeline before editing it, instead of guessing at YAML structure
- judging whether a failure is new or chronic, from the recent-outcome list
- a duration baseline to compare a slow run against

Replaces: `get_pipeline` + `get_pipeline_data` + `list_pipeline_runs`, done by hand.

## Querying failures

### `list_pipeline_runs`
Arguments:
- `status` (`FAILED`, `RUNNING`, etc.)
- `time_from`, `time_to` (ISO 8601) — defaults to the last 24 hours; pass both (at most 7 days
  apart) for anything older
- `pipeline_run_ids` (comma-separated IDs)

Use for:
- finding recent failed runs

### `get_pipeline_run` / `get_task_run`
Required arguments:
- `pipeline_run_id` / `task_run_id`

Fetch one run by ID, however long ago it ran — no time window applies. `get_task_run` returns
the task run's `pipelineRunId`, so a task run ID alone is enough to start.

Use for:
- looking up a run from a URL, alert or bare UUID (prefer these over a `list_*` call filtered by ID)
- validating whether a UUID is a pipeline run or task run ID

### `list_task_runs`
Arguments:
- `status` (`FAILED`, `WARNING`, etc.)
- `pipeline_ids` (comma-separated IDs)
- `integration`, `task_run_ids`, `time_from`, `time_to` (window defaults to the last 24 hours,
  even when filtering by ID; pass both, at most 7 days apart, for anything older)

Use for:
- finding failed tasks inside one or more pipelines
- pulling integration-level context and retry history

### `list_operations`
Arguments:
- `task_run_id`
- optional filters: `status`, `operation_type`, `integration`, `time_from`, `time_to` (window
  defaults to the last 24 hours, even with `task_run_id`; for an older task run pass both,
  spanning its start to completion)

Use for:
- seeing sub-operations (dbt models, SQL statements, sync steps)

## Fetching diagnostics

### `list_task_run_logs`
Required arguments:
- `pipeline_run_id`
- `task_run_id`

### `download_task_run_log`
Required arguments:
- `pipeline_run_id`
- `task_run_id`
- `filename`

Optional arguments:
- `range_header` (for large logs, use `bytes=-262144` for the tail)

### `list_task_run_artifacts`
Required arguments:
- `pipeline_run_id`
- `task_run_id`

### `download_task_run_artifact`
Required arguments:
- `pipeline_run_id`
- `task_run_id`
- `filename`

## Taking action

### `list_pipelines`
No arguments.

Use for:
- matching by pipeline name/alias
- checking pipeline metadata including `storageProvider`

### `get_pipeline`
Read-only. Fetch a single pipeline's metadata: `storageProvider`, `defaultBranch`, version numbers. Provide exactly one selector:
- `pipeline_id`, **or**
- `alias`, **or**
- `repository` + `yaml_path` (both required together)

Optional: `version`, `branch`, `commit`.

### `get_pipeline_data`
Read-only. Fetch a pipeline's full definition. Same selectors and optional arguments as
`get_pipeline`.

Use for reading the definition before a fix, and for checking that a merged fix is live. For Git-backed pipelines, the repo YAML remains the source of truth for edits.

### `start_pipeline`
Required arguments:
- `pipeline_id_or_alias`

Optional arguments:
- `branch`
- `commit`
- `environment`
- `versionNumber` — for a draft of an Orchestra-backed pipeline. Left out, the published version runs
- `taskIds`, with `continueDownstreamRun` to also run what follows them. Without `taskIds`,
  `continueDownstreamRun` is rejected
- `runInputs`
- `inputSet` — name of one of the pipeline's
  [input sets](https://docs.getorchestra.io/docs/core-concepts/variables/inputs#input-sets),
  filling every input `runInputs` leaves out. A run uses at most one set, and `runInputs` wins
  per input. A name the version being run doesn't declare is rejected with `400` and starts no
  run, so read the set names off the pipeline definition rather than guessing from the
  environment — an environment called `production` implies nothing about a set called `prod`.

### `get_pipeline_run`
Required arguments:
- `pipeline_run_id`

Poll it with the `pipelineRunId` that `start_pipeline` returned, and read `runStatus`.

### `cancel_pipeline_run`
Required arguments:
- `pipeline_run_id`

### `pause_pipeline`
Arguments:
- `pipeline_id_or_alias` (required)
- `paused` (required) — `true` to pause, `false` to unpause

Pausing stops schedules, sensors, trigger events and `start_pipeline` calls from starting new
runs, without touching the pipeline's tasks or definition. Reach for it when a pipeline is
failing repeatedly and the fix will take a while — it stops the noise without editing or
deleting anything, and unpausing restores the previous behaviour exactly. It does **not** stop
a run already in flight; cancel that with `cancel_pipeline_run`. Needs a read-and-write (not
read-only) credential. It shows in the audit trail as **Pipeline paused** when the connection
authenticates as a person — an OAuth sign-in or a user API key — or as a service account key,
which is recorded against the account as `<name> (service account)`. A workspace API key writes
no audit-trail entry at all, so don't promise a record of who paused it without knowing which
credential the connection uses.

Prefer this over pausing every task individually: a paused *task* is removed from the DAG while
the rest of the pipeline keeps running, which is a different outcome. See
[pausing a pipeline](https://docs.getorchestra.io/docs/core-concepts/pipelines/running-and-retrying-pipelines#pausing-a-pipeline).

### `validate_pipeline`
Required arguments:
- `pipeline_definition`

### `create_pipeline`
Use for creating Orchestra-backed pipelines.

### `update_pipeline`
Arguments:
- `pipelineId` or `alias` (one is required)
- `data` (required) — the whole definition, not only the part that changed
- `published` (required) — `false` saves a draft. Send `true` only once the user approves

Use for updating Orchestra-backed pipelines only.

## Useful supporting tools

### `list_accounts`
Lists the workspaces the current credential can act on. A workspace API key is issued to one
workspace and lists only that one; an OAuth connection, a personal **user API key**, or a
**service account** key whose creator chose more than one workspace, can each span several. Call it first whenever
the user mentions more than one workspace, then pass the chosen id as `account_id` on the tools
that take it.

Passing it stops being optional once the credential spans several workspaces. A
single-workspace credential silently targets its own workspace, but a multi-workspace one has
no default and refuses the call until it is told which workspace to act in. Read that refusal
as "say which workspace", not as a broken credential — and prefer a credential scoped to one
workspace per connection, which removes the question entirely. See
[User API Keys](https://docs.getorchestra.io/docs/organisation-settings/user-api-keys).

### `list_assets`
Filterable by asset type/integration. Useful when diagnosing missing tables or lineage gaps.

### `get_pipeline_run_lineage_url`
Returns the Orchestra lineage URL for a pipeline run.

### Integration connections — `list_integration_connections`, `get_integration_connection`, `create_integration_connection`, `update_integration_connection`, `delete_integration_connection`
Connections are managed through the API and MCP as well as the Orchestra UI, so a workspace's
connections can be read, created and maintained from a script, a CI job or an agent rather than
clicked through Connections → Integrations. Three things this changes in practice:

- **Don't ask a user to read a connection id out of the UI.** `list_integration_connections`
  returns every connection with its `connectionId` — the `descriptive_name_NNNNN` value that
  pipeline YAML's `connection:` field needs. Look it up rather than asking for it, and never
  invent the numeric suffix: Orchestra assigns it at creation.
- **Shape a new connection against the integration's own schema.** `get_integration` returns that
  integration's `auth_schema`; each item's `name` is the parameter `create_integration_connection`
  expects. This is the same parameter list an external credential store's secret JSON has to carry.
  `format: password` marks a secret field, but it does not mark every one — a credential whose
  value the UI has to render differently carries a different `format`. The GCP integrations are
  the case to know: BigQuery, Cloud Run, Cloud Functions, Cloud Storage, Dataflow, Dataform,
  Datastream, Dataproc and GKE all take `service_account_json` as `format: json` (a
  file-uploadable textarea), and it still holds the service account's private key. Decide whether
  a field is secret from what it holds, not from `format` alone, before you log it, echo it back
  to the user, or write it anywhere
  ([BigQuery](https://docs.getorchestra.io/docs/integrations/gcp_big_query),
  [GKE](https://docs.getorchestra.io/docs/integrations/gke)).
- **Bulk setup is scriptable, the secrets are still the user's to supply.** Creating twenty
  connections is a loop, not twenty forms, but the credential values must come from the user or
  their secret store at run time — never from a repo, a pipeline YAML or an eval fixture.

Secret parameters come back obfuscated on every read, so a connection's stored credential can
never be recovered through these tools — only replaced.

A connection also carries `allowedEnvironmentIds`, the environments whose runs may use it; an
empty list means every environment. This is worth checking when a task is **skipped** rather than
failed and its message names the environments a connection is allowed in — the credential is fine,
the run's environment just isn't on the list. The same restriction makes a sensor check error and
suppresses an alert, and an agent can only use the connection if one of the agent's own
[allowed environments](https://docs.getorchestra.io/docs/ai-agents/agents#allowed-environments) is
on it -- an agent left with none can use unrestricted connections only, so restricting a connection
is what takes it away from every agent that hasn't been granted a matching environment. Updating
`allowedEnvironmentIds` is a request of its own: it cannot be
changed in the same call as any other field of the connection. See
[restricting a connection to environments](https://docs.getorchestra.io/docs/core-concepts/tasks/connections#restricting-a-connection-to-environments).

Docs: https://docs.getorchestra.io/docs/core-concepts/tasks/connections#can-i-manage-connections-programmatically

## Constraints and behavior notes

- `list_pipeline_runs`, `list_task_runs` and `list_operations` return only the **last 24 hours**
  when called without `time_from`/`time_to`, even when filtered by an ID. To fetch one run by ID,
  use `get_pipeline_run` / `get_task_run`, which have no window. Otherwise pass both (at most 7
  days apart) for anything older — an out-of-window run comes back as an empty list, not an
  error, so an empty result is not proof that nothing ran or failed.
- Prefer batching calls (`list_*`) before deep downloads.
- Git-backed pipelines cannot be edited with `update_pipeline`; provide a repo-level fix instead.
- `list_task_runs` and `list_task_runs_for_pipeline_run` include superseded attempts by
  default, so a retried task appears more than once. Pass `include_superseded=false` for a
  failure list. The composite tools already do.
- A 403 means the Metadata API is not enabled for the workspace, not a bad key. Say so and
  ask the user to have a workspace admin enable it, rather than retrying.
- The server accepts either an OAuth sign-in or an API key. An OAuth connection acts as the
  user who signed in and can never exceed that user's own permissions, so a tool may fail on
  permissions alone even though the connection is healthy — don't read that as a bad
  credential. A connection granted only the `orchestra:read` scope (or using a read-only API
  key) rejects anything that changes state: `start_pipeline`, `pause_pipeline`,
  `cancel_pipeline_run`, `create_pipeline`, `update_pipeline`. Prepare the change and hand it
  to the user rather than retrying. See [Orchestra MCP](https://docs.getorchestra.io/docs/mcp).
- A **user API key** behaves like an OAuth sign-in for permissions — it acts as the person who
  created it and can never exceed what that person can do in the app — and a read-only one
  refuses the same state-changing tools as above. Unlike a workspace key it also expires, and
  it is revoked when its owner loses access to the workspace or leaves the organisation. So a
  credential that worked yesterday can start failing authentication with nothing else changed:
  don't read that as an Orchestra outage and don't retry it. Say the key needs replacing, and
  that its owner manages it under Settings → Personal → Personal API keys. See
  [User API Keys](https://docs.getorchestra.io/docs/organisation-settings/user-api-keys).
- A **service account** key is the third option, and the one for shared automation: a CI
  pipeline, a deployed script, an MCP connection a team shares. It has permissions of its own
  through the workspace groups it is placed in rather than borrowing a person's, it can cover
  several workspaces, it is read-only or read-and-write — a read-only one refusing the same
  state-changing tools as above — and it keeps working when the person who created it leaves.
  Like user keys it expires (30, 90 or 365 days). Service accounts are available on the Scale Up
  and Enterprise plans, so don't recommend one without checking the plan; a workspace API key
  still works for existing automation. See
  [Service Accounts](https://docs.getorchestra.io/docs/organisation-settings/service-accounts).
- Which credentials leave a trace decides what the audit trail can be used for. Actions taken
  with a **user API key** are recorded against its owner in the
  [audit trail](https://docs.getorchestra.io/docs/organisation-settings/audit-trail), shown as
  **via API key** with the key id; actions taken with a **service account** key are recorded
  against the account, shown as `<name> (service account)`; actions taken with a **workspace API
  key** are not recorded there at all. So recommend a user API key for an MCP client a person
  runs themselves and a service account key for shared automation, and treat a workspace key as
  the one that goes unlogged. That last case is why the audit trail is not a complete record of
  state-changing tool calls — don't offer it as evidence of who started, paused or cancelled
  something without first establishing the connection wasn't using a workspace key. See
  [Orchestra MCP](https://docs.getorchestra.io/docs/mcp#connect-with-an-api-key).
