# Orchestra pipeline YAML authoring

Schema reference for creating and editing Orchestra pipeline definitions (`version: v1`).
Use with the `edit-orchestra-pipeline` skill and the tooling in [Validation](#validation).

Official docs: [docs.getorchestra.io](https://docs.getorchestra.io).

## File layout

- Default directory in Git-backed repos: `orchestra/<descriptive-name>.yml`
- Orchestra accepts `.oml`, `.yaml` and `.yml` definitions — match the repo, and see [OML](#oml-oml) below
- If the repo uses another convention (`pipelines/`, `.orchestra/`), match existing files
- Derive a short kebab-case filename from the pipeline purpose when the user does not specify one

Before writing, list existing pipeline YAML in the repo and read one or two files that use
similar integrations (task group IDs, connection naming, schedules).

## Git-backed pipelines: how a change goes live

A committed file is not automatically a deployed pipeline. Orchestra only picks a change up
when it lands on **that pipeline's default branch**: the provider sends a push webhook,
Orchestra matches the changed files to pipelines, then fetches, validates and updates the
pipeline ([GitBridge sync](https://docs.getorchestra.io/docs/git-control-and-ci-cd/supported-git-providers/github#how-does-gitbridge-sync-pipeline-files-from-github)).

- **A push to any other branch changes nothing.** The live pipeline keeps the default
  branch's definition until the PR merges — which is what makes a branch run a safe way to
  prove a change before review.
- **A run against a branch uses that branch's version of the file**, so `start_pipeline`
  with `branch=<fix-branch>` exercises the committed-but-unmerged definition.
- **Saving in the Orchestra editor commits for you**, through the editing user's own Git
  connection, to the working branch (created from the default branch if it is new), so the
  commit is attributed to that person. The workspace connection only ever reads
  ([what happens when you save](https://docs.getorchestra.io/docs/git-control-and-ci-cd#what-happens-when-you-save-a-git-backed-pipeline)).
- **The pipeline's folder follows the YAML file, so a move in Git is the move.** A Git-backed
  pipeline has no folder of its own to set: Orchestra derives it from the repository and the
  directory holding the YAML file on that pipeline's default branch. The default-branch rule
  above applies here too — moving the file on a feature branch changes nothing on the pipelines
  page until it merges — and Orchestra's own **Move** action is disabled for these pipelines, so
  reorganising directories is how you reorganise them. Going the other way, migrating an
  Orchestra-backed pipeline to Git **clears** any folder someone set by hand, because the path
  decides it from then on
  ([Folders](https://docs.getorchestra.io/docs/core-concepts/pipelines/folders)).
- **When the default branch is protected, get the files onto it before switching storage.**
  Flipping an Orchestra-backed pipeline to Git from its settings in the UI makes Orchestra push
  the YAML, and branch protection blocks that: the change goes out as a pull request and the
  pipeline drops into a **draft** state meanwhile. Schedules run from the file on the default
  branch, so scheduled runs can stop until that PR merges — across a bulk migration that is every
  pipeline at once, which is why this is worth asking about before recommending the UI route.
  Instead land the downloaded YAML files on the default branch in one PR, pull it locally, then
  switch each pipeline over with
  [`orchestra pipeline migrate`](https://docs.getorchestra.io/docs/git-control-and-ci-cd/orchestra-cli#pipeline-migrate)
  (`--path`, plus `--alias` or `--pipeline-id` to pick the pipeline). That command commits and
  pushes the path itself before it changes the storage setting, and offers a migration branch if
  the push is blocked anyway
  ([migrating with a protected default branch](https://docs.getorchestra.io/docs/git-control-and-ci-cd/git-control#migrating-existing-pipelines-to-git-when-your-default-branch-is-protected)).
- **Deleting a Git-backed pipeline is two steps.** Deleting it in Orchestra leaves the
  definition file in the repository; removing the file through normal git-flow is a separate
  action ([Git control](https://docs.getorchestra.io/docs/git-control-and-ci-cd/git-control)).
- **Which provider the repo is on doesn't change any of the above.** GitBridge works the same
  across [the supported providers](https://docs.getorchestra.io/docs/git-control-and-ci-cd/supported-git-providers):
  GitHub, GitHub Enterprise Cloud, GitLab, Azure DevOps and Bitbucket. A repo on a **GHE.com
  tenant** is a supported home for Git-backed pipelines — the workspace connects through a
  GitHub App that the customer's own organisation owns on that tenant, one App per GitHub
  organisation, so setup needs an owner of that organisation rather than only an Orchestra
  admin ([Connect GitHub Enterprise Cloud](https://docs.getorchestra.io/docs/git-control-and-ci-cd/supported-git-providers/github-enterprise)).
  **GitHub Enterprise *Server* is not supported** — don't plan a Git-backed migration around a
  self-hosted GHES instance. If the tenant IP-restricts access, Orchestra's IPs have to be on
  the allow list before any of this syncs.
- **Disconnecting the workspace Git connection is not a local undo.** For GitHub, every
  workspace shares one App installation, and disconnecting in Orchestra uninstalls that App —
  the same blast radius as removing it from the GitHub organisation, so it takes Git-backed
  pipelines offline in **every** workspace on that installation, not just this one. Treat it as
  an org-wide change and confirm before suggesting it
  ([Connect GitHub](https://docs.getorchestra.io/docs/git-control-and-ci-cd/supported-git-providers/github)).

## Document structure

```yaml
version: v1
name: '<descriptive name> #tag1 #tag2'
pipeline:
  <task_group_id>:           # descriptive name or uuid4
    tasks:
      <task_id>:             # descriptive name or uuid4
        integration: <INTEGRATION>
        integration_job: <JOB_TYPE>
        parameters:
          # integration-specific params
        depends_on: []       # other task IDs within this group
        name: <Human readable task name>
        # tags: omit entirely if no tags — do NOT include tags: []
        connection: <connection_id or ${{ ENV.VAR }}>  # omit if not needed
    depends_on: []           # list of task_group_ids this group waits for
    name: '<Stage Name>'
```

### Required fields

- `version: v1`
- `name:` — include `#tags` for discoverability when useful
- Each task: `integration`, `integration_job`, `parameters`, `depends_on`, `name`
- Omit `tags` when unused — never write `tags: []`

## Integration reference

| Integration | integration_job | Key parameters |
|---|---|---|
| FIVETRAN | FIVETRAN_SYNC_ALL | `connector_id` |
| DBT_CORE | DBT_CORE_EXECUTE | `commands`, `package_manager` (PIP\|POETRY\|UV), `python_version` (3.11\|3.12\|3.13\|3.14, default 3.12), `project_dir`, `shallow_clone_dirs` |
| PYTHON | PYTHON_EXECUTE_SCRIPT | `command`, `package_manager` (PIP\|POETRY\|UV), `python_version` (3.11\|3.12\|3.13\|3.14, default 3.12), `build_command`, `source: GIT`, `project_dir`, `environment_variables`, `set_outputs` |
| SNOWFLAKE | SNOWFLAKE_RUN_QUERY | `statement`, `role`, `database`, `schema` |
| SNOWFLAKE | SNOWFLAKE_RUN_TEST | `statement`, `error_threshold_expression`, `warn_threshold_expression` |
| GCP_BIG_QUERY | GCP_BQ_RUN_QUERY_JOB | `query` |
| GCP_CLOUD_RUN | GCP_CLOUD_RUN_EXECUTE_JOB | `job_name` |
| TABLEAU_CLOUD | TABLEAU_REFRESH_EXTRACT | `project_name`, `datasource_name` |
| POWER_BI | POWER_BI_REFRESH_DATASET | `dataset_id` |
| HTTP | HTTP_REQUEST | `path`, `method`, `body`, `custom_headers` |
| MARIADB | MARIADB_RUN_QUERY | `statement` |
| ORACLE | ORACLE_RUN_QUERY | `statement`, `execution_mode` (SYNCHRONOUS\|SCHEDULER_JOB, default SYNCHRONOUS), `set_outputs` |
| GCP_CLOUD_STORAGE | GCP_CLOUD_STORAGE_GET_FILE / GCP_CLOUD_STORAGE_PUT_FILE | `bucket`, file paths |
| ORCHESTRA | APPROVAL | `message_integration`, `message_connection_id`, `message_destination` |
| ORCHESTRA | RUN_AGENT | `agent_id`, `prompt`, `set_outputs`, `model_id`, `effort`, `llm_integration`, `llm_connection_id` |
| ORCHESTRA | TRIGGER_PIPELINE | `pipeline_id` (uuid **or alias** of a **published** pipeline); optional `run_inputs`, `input_set`, `branch` |
| OPEN_AI | OPEN_AI_CHAT | `prompt`, `model`, `context`, `instructions`, `set_outputs` |
| AWS_LAMBDA | AWS_LAMBDA_EXECUTE_ASYNC_FUNCTION | `function_name` |
| AWS_BATCH | AWS_BATCH_SUBMIT_JOB | `job_queue`, `job_definition`, `job_name`, `parameters`, `container_overrides`, `timeout_seconds`, `tags` |
| AWS_SES | AWS_SES_SEND_EMAIL | `from_address`, `to`, `subject`, `body_text`; optional `cc`, `bcc`, `reply_to`, `body_html`, `attachments`, `attachment_encoding` (utf-8\|base64), `aws_region` |
| ESTUARY | ESTUARY_CHECK_FLOW | `task`, `error_threshold`, `warn_threshold` |
| LIGHTDASH | LIGHTDASH_REFRESH_DASHBOARD | `dashboard_id`, `invalidate_cache` |
| LIGHTDASH | LIGHTDASH_CLEAR_RESULTS_CACHE | `scope` (PROJECT\|DASHBOARD\|CHART), `content_uuid` (required when `scope` is DASHBOARD or CHART) |
| GITLAB | GITLAB_RUN_PIPELINE | `project`, `ref`, `variables`, `inputs` |
| AZURE_FUNCTIONS | AZURE_FUNCTIONS_RUN_FUNCTION | `resource_group`, `function_app_name`, `function_name`; optional `payload`, `subscription_id`, `enable_polling` |
| ATTIO | ATTIO_QUERY_RECORDS | `object_slug`; optional `record_id`, `filter`, `sorts` (JSON strings), `max_records` (1-1000, default 500), `set_outputs` (default true) |
| ATTIO | ATTIO_UPSERT_RECORD | `object_slug`, `values` (JSON string); `matching_attribute` **or** `record_id` |
| SPOTFIRE | SPOTFIRE_TRIGGER_AUTOMATION_JOB | `job_path` (library path) **or** `job_id` (library GUID) — exactly one; both are optional in the schema |
| METABASE | METABASE_REFRESH_DASHBOARD | `dashboard_id` (integer, from the dashboard URL) |
| METABASE | METABASE_REFRESH_QUESTION | `question_id` (integer, from the question URL) |
| AGILE_DATA_ENGINE | AGILE_DATA_ENGINE_RUN_WORKFLOW | `dag_id` (the workflow name); optional `dag_parameters` (a **mapping**, not a JSON string) |
| SLACK | SEND_SLACK_MESSAGE | `channel_name`; optional `text`, `blocks`, `attachments`, `unfurl_links`, `unfurl_media`, `thread_ts`, `set_outputs` |
| SNOWPLOW | SNOWPLOW_GET_DATA_STRUCTURE | `schema_vendor`, `schema_name`, `environment` (VALIDATED\|DEV\|PROD); optional `schema_version`, `schema_format` (default `jsonschema`) |
| INFORMATICA_IICS | INFORMATICA_IICS_RUN_TASKFLOW | `taskflow_api_name`; optional `inputs` (a **JSON string**, not a mapping) |

### TRIGGER_PIPELINE needs a published target

`TRIGGER_PIPELINE` starts another pipeline in the same account, and that pipeline has to be
published -- pointing it at a draft fails the task immediately rather than queueing anything.

`pipeline_id` names the child by **UUID or alias**. Prefer the alias when the same pipeline file
is deployed to more than one Workspace: an alias is the same in every Workspace where a UUID is
not, so the task reaches the right child in development and in production without the file being
edited per Workspace
([pipeline aliases](https://docs.getorchestra.io/docs/core-concepts/pipelines#what-is-a-pipeline-alias)).

Give the child run its inputs with `run_inputs`, or name one of the child pipeline's input sets
with `input_set` to fill everything `run_inputs` leaves out. The two combine, with `run_inputs`
winning per input. A name no input set on the child matches fails the child run as soon as it
starts, so a typo here surfaces downstream rather than on the triggering task
([Trigger Pipeline](https://docs.getorchestra.io/docs/integrations/orchestra/trigger_pipeline)).

### dbt major version is a repository fact, not a task parameter

`DBT_CORE_EXECUTE` has no dbt-version field. The task runs whichever dbt the project's
`requirements.txt` / `pyproject.toml` installs, so moving between dbt Core 1.x and dbt v2
(`dbt-oss>=2,<3`) is a change to the repo, never to the pipeline YAML. Don't offer a task
parameter for it, and don't assume 1.x when writing `commands`.

What that changes in `commands` when the project is on v2:

- `--select` / `-s` only. dbt v2 **errors** on `--models`, `--model` and `-m`, so a command
  carried over from a 1.x project (or converted from another orchestrator) fails the task.
- Drop `--partial-parse` and `--no-partial-parse`; v2 does not accept them.
- `threads` in the profile is a cap on Snowflake and Databricks, where v2 manages parallelism
  itself — so lowering it is no longer a reliable way to throttle a run.

`--defer --state latest_production` is unaffected: a v2 manifest is readable by dbt Core 1.x, so
Slim CI keeps working while production and CI sit on different majors
([Running dbt v2 in Orchestra](https://docs.getorchestra.io/docs/guides/dbt-core/orchestra-setup#running-dbt-v2-in-orchestra)).

`package_manager: PIP` on a dbt Core task no longer means pip does the install. Orchestra builds
the environment with `uv pip install -r requirements.txt` and falls back to
`pip install -r requirements.txt` if that fails, or if a pip environment variable uv does not read
is set — `PIP_CONSTRAINT` is the one the docs name. `PIP_INDEX_URL` and `PIP_EXTRA_INDEX_URL` are
passed through to uv, so a private index keeps working. Two things follow for authoring and for
diagnosis: a build log under `PIP` may carry uv's resolver errors rather than pip's, and a project
that pins through `PIP_CONSTRAINT` is quietly on the pip fallback rather than uv, so a requirements
file that resolves differently under the two is worth ruling out before blaming the dbt command. `POETRY` (`poetry install`) and `UV` (`uv sync`) are unchanged
([Execute dbt Core Command](https://docs.getorchestra.io/docs/integrations/dbt_core/dbt_core_execute)).

Parameters that hold a JSON object — `body` and `custom_headers` on HTTP, `arguments` on AWS
Glue, `environment_variables` on Python and dbt Core, `variables` and `inputs` on GitLab,
`payload` on Azure Functions, `filter` and `sorts` on Attio Query Records and `values` on
Attio Upsert Record — are **strings**, not YAML mappings.
Write them quoted (`environment_variables: '{}'`, `body: '{"id": 1}'`). A bare `{}` or a nested
YAML block is the wrong type and the schema rejects it; this is an easy one to get wrong when
porting a dict straight out of Airflow or Dagster, where it really is a mapping.

AWS Batch is the exception: `parameters` and `container_overrides` on `AWS_BATCH_SUBMIT_JOB`
really are YAML mappings, not quoted strings. `dag_parameters` on
`AGILE_DATA_ENGINE_RUN_WORKFLOW` is the same -- an object in the schema, so write it as a nested
block. Check the schema for the specific parameter rather than applying either habit across the
board.

`AWS_BATCH_SUBMIT_JOB` submits one job to a queue and waits for it. Single-container jobs on
EC2 or Fargate only — array jobs and multi-node parallel jobs aren't supported. A
`job_definition` without `:<revision>` resolves to the latest active revision. `timeout_seconds`
is a per-attempt limit with a minimum of 60, enforced by Batch. A task that hits its own
`configuration.timeout` fails **and terminates the job**, so the connection's role needs
`batch:TerminateJob`; if that call fails the task still fails and the job may keep running.
Cancelling the task terminates the job too. A job state time limit action on the queue is still
worth setting to bound queue waits, but it is now a backstop rather than the only thing that
stops a job Orchestra has given up on.
Orchestra injects `ORCHESTRA_ACCOUNT_ID`, `ORCHESTRA_PIPELINE_RUN_ID`, `ORCHESTRA_TASK_RUN_ID`
and `ORCHESTRA_WEBHOOK_URL` into the container's environment, so `container_overrides.environment`
adds to that rather than replacing it. The integration is in beta and may not be enabled on an
account. See [AWS Batch](https://docs.getorchestra.io/docs/integrations/aws_batch) and
[Submit Job](https://docs.getorchestra.io/docs/integrations/aws_batch/aws_batch_submit_job).

`AWS_BATCH_SUBMIT_JOB` and `AWS_ECS_RUN_TASK` both take an optional `tags` mapping of key-value
strings, put on the job or task so IAM policies and cost reports can match on them. It is a real
YAML mapping like `container_overrides`, not a quoted JSON string. Keys are 1-128 characters and
must not start with `orchestra:` or `aws:` — those prefixes are reserved, so a tag carried over
from another orchestrator's naming scheme may need renaming. Values may be empty and are capped
at 256 characters, and AWS allows at most 50 tags on a job or task.

Those reserved keys belong to a separate connection-level setting, **Tag jobs with Orchestra
IDs** (`tag_with_orchestra_ids`), which is off by default and is not a task parameter — turning it
on makes Orchestra add `orchestra:workspace_id`, `orchestra:pipeline_id`,
`orchestra:pipeline_run_id` and `orchestra:task_run_id` to everything it starts on that
connection, and those four count against the 50. Either way of tagging needs `batch:TagResource`
or `ecs:TagResource` on the role, and without it AWS rejects the submit or run request outright
rather than dropping the tags, so a pipeline that gains `tags` against an unchanged role fails at
the task. The payoff is being able to scope `batch:TerminateJob` / `ecs:StopTask` to
`aws:ResourceTag/orchestra:workspace_id`; jobs and tasks started before the setting was turned on
carry no tags, so Orchestra cannot stop those. See [AWS Batch](https://docs.getorchestra.io/docs/integrations/aws_batch)
and [AWS ECS](https://docs.getorchestra.io/docs/integrations/aws_ecs).

`AWS_SES_SEND_EMAIL` takes its recipients as YAML arrays: `to`, `cc` and `bcc` are each a
list of address strings, not a newline-separated block of text, so an upstream task's output
that is already a list of addresses can be passed straight in. One task run sends **one**
email to everyone across the three fields combined, up to SES's limit of 50 recipients — it
is not a per-address fan-out, so a failure fails the whole send rather than one recipient.
`from_address` must be an identity verified in the sending region. The body fields are
`body_text` (required) and `body_html` (optional alternative part), not a single `message`.
See [Send Email](https://docs.getorchestra.io/docs/integrations/aws_ses/aws_ses_send_email).

`LIGHTDASH_CLEAR_RESULTS_CACHE` marks cached query results stale for **every** viewer of the
project, dashboard or chart named by `scope`, including embedded ones. `content_uuid` is the
UUID from the Lightdash URL and is required for `DASHBOARD` and `CHART` scope — a dashboard
slug is rejected. Reach for it after the models behind a chart have loaded. It is not the same
as `invalidate_cache` on `LIGHTDASH_REFRESH_DASHBOARD`, which only bypasses the cache for the
queries that one task runs. The job is in beta and may not be enabled on an account. See
[Clear Results Cache](https://docs.getorchestra.io/docs/integrations/lightdash/lightdash_clear_results_cache).

`ATTIO_UPSERT_RECORD` writes **one** record per task run, so a model's worth of rows means one task
per record via the [MetaEngine](https://docs.getorchestra.io/docs/core-concepts/tasks/metaengine#metaengine-tasks),
not a list in `values`. It needs `matching_attribute` (the attribute slug Attio matches an existing
record on, e.g. `domains` for companies) unless `record_id` names the record outright, and the
matching attribute's own value has to be present in `values`. Re-running with the same data updates
the record rather than creating a duplicate — except that a multiselect attribute is **replaced** by
the list supplied, apart from the matching attribute itself, where new values are added to the
existing ones.

`ATTIO_QUERY_RECORDS` pages through an object and stores the records as the task's `results` output
when `set_outputs` is true (the default). `max_records` caps that at 1000 and defaults to 500
because the output has a size limit; hitting the cap **succeeds** with a message saying it stopped
there, and records too large to store end the task in a **warning**, so neither shows up as a
failure. Paging is offset-based, so set `sorts` whenever a query can span pages and writes to the
object are possible, or keep `max_records` under 500 to stay in one page. `record_id` fetches a
single record and ignores `filter`, `sorts` and `max_records`. The API key's scopes are per job —
`record_permission:read-write` and `object_configuration:read` for the upsert, read-only for the
query — and a connection test passes without them, so a scope gap surfaces as a forbidden error at
run time. See [Attio](https://docs.getorchestra.io/docs/integrations/attio),
[Query Records](https://docs.getorchestra.io/docs/integrations/attio/attio_query_records) and
[Upsert Record](https://docs.getorchestra.io/docs/integrations/attio/attio_upsert_record).

`SPOTFIRE_TRIGGER_AUTOMATION_JOB` hands the job to Spotfire Server and stops there: the task
succeeds as soon as Spotfire **accepts** it, not when the job finishes, so a green task says the
report refresh started and nothing about whether it worked. Only an outright rejection — a path
that doesn't resolve, a permission the API client lacks — fails the task. Treat it as the last
task in a chain rather than something downstream work depends on, and point the user at
**Automation Services** activity in Spotfire (the task message carries the Spotfire job ID) for
the real outcome; `configuration.timeout` and retries do nothing useful here because there is no
polling to time out. Identify the job with exactly one of `job_path` or `job_id` — the schema
makes both optional, so supplying neither is a run-time failure rather than a validation error.
Permissions are the other run-time surprise: saving the connection only makes a read-only
Automation Services call, so it passes while the client still lacks **Read** and **Execute** on
the library folder holding the job (and **Write** on any folder the job saves back to). See
[Spotfire](https://docs.getorchestra.io/docs/integrations/spotfire) and
[Trigger Automation Services Job](https://docs.getorchestra.io/docs/integrations/spotfire/spotfire_trigger_automation_job).

Metabase has no extract to refresh -- its questions query the warehouse live -- so both jobs are
re-runs that bypass the cache, and their real value is as a **check** that the content still runs.
`METABASE_REFRESH_DASHBOARD` re-runs every question on the dashboard and **fails if any one of
them fails**, naming the broken questions in the task message, which makes it a usable
post-transformation canary for a renamed or dropped column. Two limits shape where it belongs in a
pipeline: each question has 4 minutes and the whole dashboard 15, and query-builder questions are
re-run **without** the dashboard's filters because Metabase's API can't apply them outside the
dashboard, so a question narrowed by a filter default is verified but its cached result is not
refreshed. The task clears the dashboard cache first -- which does cover those questions -- only on
Pro and Enterprise, and only when the API key's group has **curate** access to the collection;
with **view** access it still re-runs everything, so a missing permission shows up as a stale
panel rather than a failure. Text, heading and link cards are skipped, and a dashboard with no
questions ends in a **warning**. `METABASE_REFRESH_QUESTION` is the same thing for one saved
question (4 minutes), and takes a model's ID at `/model/` just as happily as a question's. Both
IDs are the integer at the start of the last URL segment -- `12` in `/dashboard/12-sales`. See
[Metabase](https://docs.getorchestra.io/docs/integrations/metabase),
[Refresh Dashboard](https://docs.getorchestra.io/docs/integrations/metabase/metabase_refresh_dashboard)
and [Refresh Question](https://docs.getorchestra.io/docs/integrations/metabase/metabase_refresh_question).

`AGILE_DATA_ENGINE_RUN_WORKFLOW` triggers an ADE workflow and polls it to completion, so unlike
Spotfire it is a real wait. `dag_id` is the workflow **name** as shown in ADE Workflow
Orchestration, and `dag_parameters` is an optional mapping of ADE's own run parameters (`load`,
`loads`, `package`, `packages`, `skip_preconditions`, `on_error_pause_dag`, `trigger_workflows`)
for running part of a workflow. The workflow has to be **enabled** in ADE: ADE does not schedule a
run for a paused workflow, so the task polls a run that never starts until it times out, and a run
ADE reports as `NOT_SCHEDULED` fails the task outright -- check that first when an ADE task hangs.
Two gaps are worth saying out loud rather than treating as faults: ADE's API returns no run logs,
so the only place to see why a run failed is ADE Workflow Orchestration, and it cannot stop a run,
so cancelling the Orchestra task leaves the ADE workflow running (a long load has to be aborted in
the target database). A connection is scoped to one Runtime environment because its External API
key is, so `dev` and `prod` are two connections, and Design environments can't run workflows at
all. See [Agile Data Engine](https://docs.getorchestra.io/docs/integrations/agile_data_engine) and
[Run Workflow](https://docs.getorchestra.io/docs/integrations/agile_data_engine/agile_data_engine_run_workflow).

`GITLAB_RUN_PIPELINE` starts a **new** GitLab CI/CD pipeline on `ref` each time the task runs and
polls it to completion, so it is a trigger, not a "make sure this pipeline has run" check. Its two
JSON-string parameters are not interchangeable: `variables` values must all be strings and arrive as
environment variables, while `inputs` keep their JSON types (numbers, booleans, arrays) and must
already be declared under `spec:inputs` in `.gitlab-ci.yml`, which needs GitLab 17.11 or later.
Orchestra rejects invalid JSON, and non-string `variables` values, when the pipeline is saved — so a
number passed as a variable fails at save time, not at run time. `variables` also depends on the
project's **Minimum role to use pipeline variables** setting, which allows no one on new gitlab.com
projects; when it is too strict the task fails with "Insufficient permissions to set pipeline
variables", and the fix is in GitLab's project settings rather than the YAML. `inputs` are not
subject to it, which makes them the better choice where the GitLab project can take either.

Read the task's status mapping before treating a result as a failure: a GitLab pipeline left
`manual` (blocked on a manual job) and a `success` whose allowed-to-fail jobs failed both surface as
**Warning**, and `skipped` surfaces as Succeeded. A `configuration.timeout` fails the task but
leaves the GitLab pipeline running, whereas cancelling the task does cancel it. The connection takes
a personal, project or group access token — **pipeline trigger tokens are not supported**, because
they can start a pipeline but not poll or cancel it, so the obvious GitLab credential for this job
is the wrong one. Its `self_hosted_url` is the self-managed **API** URL ending in `/api/v4`, which
is a different field from the `gitlab_self_hosted_url` on a repo-backed connection below. GitLab's
API rate limit is shared across all of a user's tokens, so give Orchestra its own GitLab user where
polling has to compete. The integration and the job are both in beta and may not be enabled on an
account. See [GitLab](https://docs.getorchestra.io/docs/integrations/gitlab) and
[Run CI/CD Pipeline](https://docs.getorchestra.io/docs/integrations/gitlab/gitlab_run_pipeline).

`AZURE_FUNCTIONS_RUN_FUNCTION` invokes an HTTP-triggered function with the function app's default
host key, so the function's authorization level has to be `function` or `anonymous` — an `admin`
function can't be reached. Azure has no asynchronous invocation for HTTP triggers, so Orchestra
sends the request and waits **10 seconds**: an error inside that window fails the task, and
otherwise Orchestra stops waiting and the function carries on, or doesn't, depending on how it
handles the caller disconnecting. That makes `enable_polling` (default `true`) the parameter that
decides what the task actually reports. Left on, the task waits for the function to report its own
status through the `orchestra_task_run_id` and `orchestra_webhook_url` that Orchestra puts in the
request body — the `orchestra-sdk` package or plain HTTP, the same contract as an AWS Lambda — and
fails if nothing arrives within `configuration.timeout`, default 30 minutes. Turned off, the task
succeeds as soon as the function has been triggered, so it reports a trigger and not a result;
don't hang data-quality gating off a task configured that way. The task's `payload` reaches the
function as `task_run_data` alongside those fields, rather than as the whole body.

Every task that finishes on a callback rather than on its own request — `AZURE_FUNCTIONS_RUN_FUNCTION`,
`AWS_LAMBDA_EXECUTE_ASYNC_FUNCTION`, `HTTP_REQUEST_ASYNC`, the GCP Cloud Functions async job,
`AZURE_VM_RUN_COMMAND` and `ADF_PIPELINE_RUN` — is handed the workspace ID as well as the task run
ID, as `orchestra_account_id` in the request body, an `orchestra_account_id` request header, or an
`ORCHESTRA_ACCOUNT_ID` parameter or environment variable, depending on the integration. The code
calling back can authenticate with a workspace API key or with a user API key (`orc_uat_`) that
covers the task's workspace, and either way the key must not be read-only — a read-only key is the
quiet reason a task sits waiting until `configuration.timeout`. A user API key that covers more
than one workspace must also send that ID back as an `X-Orchestra-Account-Id` header on every
callback, or Orchestra cannot tell which workspace the update belongs to and rejects it. The
`orchestra-sdk` package sends the header for you, so this is a trap for hand-rolled HTTP
callbacks, and for an ADF web activity it means passing
`@{pipeline().parameters.ORCHESTRA_ACCOUNT_ID}` through as that header.

Two Azure limits sit underneath this and neither is a task parameter. Azure stops waiting for an
HTTP-triggered function after **230 seconds** whatever the function app's own timeout says, so
longer work belongs in a queue-triggered function that the HTTP one hands off to and that reports
back to Orchestra itself; raising `configuration.timeout` extends only Orchestra's patience, not
Azure's. And a function that does the work inline has to survive Orchestra disconnecting at the
10-second mark — in the .NET isolated worker model the cancellation token is signalled then, so a
function that honours it stops mid-run and never calls back. `subscription_id` on the task
overrides the connection's default, and the connection's app registration needs
`Microsoft.Web/sites/functions/read` and `Microsoft.Web/sites/host/listkeys/action` (Website
Contributor, or a custom role with just those two). The integration and the job are both in beta
and may not be enabled on an account. See
[Azure Functions](https://docs.getorchestra.io/docs/integrations/azure_functions) and
[Run Function](https://docs.getorchestra.io/docs/integrations/azure_functions/azure_functions_run_function).

`AWS_SECRETS_MANAGER` and `AZURE_KEY_VAULT` are in `IntegrationsEnum` but have no
`integration_job`: they are credential stores a connection reads its own credentials from, not
task types. There is no task that fetches a secret mid-run for a later task to consume, so a
pipeline that needs one is really a connection that should name the store as its **Credential
Store**. Both are in beta. See [Azure Key Vault](https://docs.getorchestra.io/docs/integrations/azure_key_vault)
and [AWS Secrets Manager](https://docs.getorchestra.io/docs/integrations/aws_secrets_manager).

`RUN_AGENT` creates an agent session from `prompt` and waits for it. Only `agent_id` and
`prompt` are required: `model_id`, `effort`, `llm_integration` and `llm_connection_id` each fall
back to the agent's own setting when omitted, so leave them out unless the run needs to differ
from the agent. `llm_connection_id` names a connection the account already holds — naming one it
doesn't fails the run — and never an API key written into the YAML. Nothing can prompt the
session again once it is created, so everything the agent needs goes in that first `prompt`. See
[Run Agent](https://docs.getorchestra.io/docs/integrations/orchestra/run_agent).

`SEND_SLACK_MESSAGE` can reply inside a thread, and hand the message it sent to a later task.
`set_outputs: true` stores the message's channel ID as the output `channel` and its message ID as
the output `ts`. `thread_ts` is the `ts` of the **first** message in a thread -- not of a reply
inside it -- and the reply has to go to the same channel, which is why the two outputs are
normally chained together rather than used separately:

```yaml
channel_name: "${{ ORCHESTRA.PIPELINE_RUN_TASKS['send_message'].OUTPUTS['channel'] }}"
thread_ts: "${{ ORCHESTRA.PIPELINE_RUN_TASKS['send_message'].OUTPUTS['ts'] }}"
```

A message ID written as a literal has to be **quoted**. Unquoted it is read as a number and loses
precision, and the reply then lands as a new message instead of failing, so this is a silent
wrong-output rather than an error to diagnose. Leave `thread_ts` unset for a new message
([Send Message](https://docs.getorchestra.io/docs/integrations/slack/send_slack_message)).

`SNOWPLOW_GET_DATA_STRUCTURE` fetches one version of a Snowplow data structure -- the JSON schema
an event or entity is validated against -- and stores it as the task output `schema`. It reads
Snowplow and changes nothing there, so it belongs upstream of whatever consumes the schema (a dbt
column check, an agent prompt), not as a deployment step. `environment` picks which deployment to
read: `DEV` or `PROD` for a deployed version, or `VALIDATED` for a version that has passed
validation without being deployed, which **requires** `schema_version`. Left out on `DEV` or
`PROD`, `schema_version` takes the latest version deployed to that environment and fails the task
when nothing is deployed there. `schema_format` defaults to `jsonschema`. The task also fails when
no data structure matches the vendor, name and format, and when the schema is too large to store
as an output -- so a downstream task should depend on it rather than assume the output exists.
Both the integration and the job are in beta, so check the account has them before writing one in.
See [Snowplow](https://docs.getorchestra.io/docs/integrations/snowplow) and
[Get Data Structure](https://docs.getorchestra.io/docs/integrations/snowplow/snowplow_get_data_structure).

`INFORMATICA_IICS_RUN_TASKFLOW` runs a **published** Informatica IDMC taskflow and polls it to
completion. The two things that decide whether it works at all are both in Informatica, not in the
YAML: the Orchestra user has to be on the taskflow's **Start** step under **Allowed Users** (or a
group it belongs to under **Allowed Groups**), and the taskflow has to be **republished after every
edit**, because Orchestra runs the last published version. Orchestra's connection check only reads
taskflow run statuses, so neither gap surfaces until the task first runs -- don't read a green
connection as proof the task will work.

`taskflow_api_name` is the **last segment of the service URL** (`/active-bpel/rt/<API name>`), found
under **Actions → Properties Detail**, not the taskflow's display name. `inputs` is a JSON **string**
of the Start input fields (`'{"region": "EMEA"}'`), unlike `dag_parameters` on Agile Data Engine
which is a mapping; the field names must match the taskflow's exactly, since Informatica rejects one
the taskflow doesn't have.

Set `timeout` deliberately here. A taskflow that Informatica **suspends** keeps the Orchestra task
running so it can be resumed in IDMC Monitor; if nobody resumes it the task times out, but the run
stays suspended in Informatica. So a timed-out task does **not** mean the taskflow stopped, and
retrying blind can leave a second run going alongside the suspended one -- check IDMC Monitor, where
runs appear as `orchestra-<task run ID>`, before retrying. Orchestra polls every 30 seconds and
stores the taskflow log when it finishes.

Rule out the account before designing around this task: taskflows on a **customer-managed
(self-hosted) runtime** are not supported, and editions without **Allowed Users** -- the free Cloud
Data Integration edition among them -- can't use the integration at all and report "No service URL is
available". The connection also needs a **native** IDMC user (SAML/SSO users can't use password
auth) and the **pod** host (`usw1.dm2-us.informaticacloud.com`), not the host you log in at.
See [Informatica IDMC](https://docs.getorchestra.io/docs/integrations/informatica_iics) and
[Run Taskflow](https://docs.getorchestra.io/docs/integrations/informatica_iics/informatica_iics_run_taskflow).

`ORACLE_RUN_QUERY` takes a whole script in `statement`, not one statement: plain SQL separated by
semicolons, and each PL/SQL block terminated by a `/` on its own line, the way SQL\*Plus wants it.
A block left without its `/` runs into whatever follows it. `EXEC proc(1)` is accepted (Orchestra
wraps it in `BEGIN ... END;`) but the rest of SQL\*Plus -- `SET`, `SPOOL`, `WHENEVER` -- is not,
and neither are bind variables like `:name`, so a script lifted out of a scheduler or a `.sql` file
usually needs trimming first. There is no schema or role parameter as there is on Snowflake: the
script runs in the connection user's schema, and switching it means starting with
`ALTER SESSION SET CURRENT_SCHEMA = <schema>;`.

`execution_mode` is the real authoring decision. **`SYNCHRONOUS`** (the default) caps a single
statement or block at 10 minutes and the whole script at 14, inside the task's own 15-minute
ceiling -- so anything longer has to be split across tasks or moved to the other mode, not given a
bigger `timeout`. **`SCHEDULER_JOB`** submits the SQL as a one-off Oracle Scheduler job and can run
as long as the task's timeout allows, but it is much narrower than it looks: exactly one PL/SQL
block -- a single plain `INSERT`, `UPDATE`, `DELETE` or `MERGE` is wrapped in one for you, but a
script of several blocks separated by `/` is refused -- at most 4,000 bytes including the `BEGIN`/`END`
Orchestra may add, no plain DDL (wrap `TRUNCATE` and friends in `EXECUTE IMMEDIATE`), no bare
`SELECT`, and `set_outputs` unavailable because a job cannot return rows. It also needs `CREATE JOB`
on the connection user and a non-zero `JOB_QUEUE_PROCESSES`, neither of which the connection check
covers. Treat long logic as a stored procedure the block calls, rather than as a bigger block.

Two consequences worth designing around. A task timeout in `SCHEDULER_JOB` mode stops Orchestra
polling but **leaves the job running in the database**, so a timed-out task is not a stopped one and
a blind retry can run the work twice -- the same trap as a suspended Informatica taskflow.
And Oracle's DDL commits: `CREATE`, `ALTER`, `DROP` and `TRUNCATE` commit everything before them, as
does an explicit `COMMIT` in the script or in a procedure it calls, so a script that fails after one
is partly applied rather than rolled back. Make such a script idempotent before relying on retries.

With `set_outputs: true` (synchronous only) the rows of the **last** statement land in the output
`results`, so a script ending in a PL/SQL block produces nothing -- end it with a `SELECT`. Oracle
returns column names **upper-cased** unless the query quoted them, which is the easy one to get
wrong downstream: write
`${{ ORCHESTRA.PIPELINE_RUN_TASKS['<task_id>'].OUTPUTS['results'][0]['ORDER_ID'] }}`, not
`['order_id']`. The matching sensor is `ORACLE_QUERY` in `SensorChecksEnum`, which passes once the
query returns at least one row and maps up to 1,000 rows to `outputs.results` with the same
upper-case keys -- past that the output is truncated and the check message records it. Its budgets
are fixed and tight: three seconds to connect, then four for the query, after which the check ends
with `Query did not finish within 4 seconds.` So a sensor query has to be cheap and well indexed,
and wants a `FETCH FIRST 1 ROW ONLY` unless the downstream tasks need the rows themselves. One
thing to settle before designing around any of this: Oracle is a **COMMUNITY** integration, so it
may not be visible on the account at all, and edge cases are less validated than a supported
integration's -- try it outside production first. See
[Oracle Database](https://docs.getorchestra.io/docs/integrations/oracle),
[Run SQL](https://docs.getorchestra.io/docs/integrations/oracle/oracle_run_query) and
[Oracle Database sensor](https://docs.getorchestra.io/docs/core-concepts/triggers/sensors/oracle).

### `compute_resource_id` pins a task to self-managed compute

In a Hybrid deployment the task runs on compute in the user's own AWS or Azure account while
Orchestra keeps the control plane. In the YAML that is one optional string **inside
`parameters:`**, not a task-level or pipeline-level field, and only three jobs accept it:
`DBT_CORE_EXECUTE`, `PYTHON_EXECUTE_SCRIPT` and `TOBIKO_CLOUD_EXECUTE`. It defaults to null,
which means Orchestra-managed compute — so it is a per-task choice and one pipeline can mix
Hybrid and Orchestra-managed tasks freely. Its value is the Resource ID registered on the
compute resource, which can't be changed after creation, so a renamed resource means a new one
and every YAML naming the old ID needs updating.

Don't invent it for other integrations — an `AWS_ECS_RUN_TASK` or `ACA_RUN_JOB` task already
runs on the user's own compute by a different route, and those parameter models set
`additionalProperties: false`, so adding `compute_resource_id` there fails validation.

Two consequences worth raising when the repo sits on a private network, since a Hybrid task
clones from inside the network and the control plane can't reach the Git server:

- The dbt Core or Python connection has to use **token authentication**; the Git connection
  method needs Orchestra to refresh tokens with the provider.
- Turn on `hybrid_only` on that connection. Orchestra normally verifies the token and the
  repository when the connection is saved, and that check runs from the control plane — which
  can't reach a Git server only the Hybrid compute can see, so a working connection fails to save
  without the flag. The cost is that the check is skipped entirely, so a wrong token or
  `repo_path` no longer surfaces at save time and the first task run is what reports it. Read a
  first-ever run failing to clone as the connection, and re-check both fields by hand, before
  going near the compute resource.
- Orchestra can't record the head commit, so a retry clones the latest commit on the branch
  rather than re-running the one that failed, and no production manifest is loaded — which is
  what `--defer --state latest_production` depends on.

See [Hybrid](https://docs.getorchestra.io/docs/deployment-options/hybrid).

## Connection format

```yaml
connection: my_snowflake_12345   # descriptive-name_XXXXX — 5-digit suffix assigned by Orchestra
connection: ${{ ENV.SNOWFLAKE_CONNECTION_NAME }}   # environment-specific, set per Environment in the UI
connection: null                 # no distinct connection needed — Orchestra uses the workspace default
```

`null` is valid and often preferable when nothing in the source distinguishes a specific
credential — never invent a placeholder suffix or a fake `${{ ENV.VAR }}` just to fill the field.
The same rule applies to any parameter that duplicates connection-level scope (e.g. a Power BI
`workspace_id`): leave it unset and let the connection's own configured value apply unless a task
genuinely needs to override it. If a required value truly can't be determined statically (an ID
only resolvable by calling a live API), use a placeholder and flag it with a `# MANUAL:` comment
rather than shipping a fabricated literal or GUID.

### Repo-backed connections: Git connection or token

Python, dbt Core and Bauplan connections point at a Git repository, and now choose **how** they
reach it: the workspace's **Git connection** (the default) or a **Token**. A personal access token
is only required on the token path, so a workspace that already connects to that provider needs no
new secret to add one of these connections — check before asking a user to mint a PAT
([Python](https://docs.getorchestra.io/docs/integrations/python),
[dbt Core](https://docs.getorchestra.io/docs/integrations/dbt_core)). Reach for a token only when
the repo sits outside the connected organisation or App installation, or the provider has no
workspace Git connection.

- **GitHub Enterprise URL** is the GHE field on these connections (previously labelled "Self hosted
  URL"). Leave it empty for github.com **and** on the Git-connection path; fill it only for a token
  against GHE — a GHE.com tenant URL, or a GitHub Enterprise *Server* API URL ending in `/api/v3`.
  Note the asymmetry with Git-backed pipelines above: GHES is a fine home for a *task's* repo even
  though Git control itself doesn't support it
  ([tasks on GHE.com](https://docs.getorchestra.io/docs/git-control-and-ci-cd/supported-git-providers/github-enterprise)).
- **Self hosted URL** is the equivalent field when `repo_source` is `GITLAB`, and follows the same
  rule: leave it empty for gitlab.com **and** on the Git-connection path, fill it only for a token
  against a self-managed instance. Don't confuse it with the GitLab *integration*'s own
  `self_hosted_url`, which is an API URL ending in `/api/v4`; this one is the instance URL
  ([Python](https://docs.getorchestra.io/docs/integrations/python),
  [dbt Core](https://docs.getorchestra.io/docs/integrations/dbt_core),
  [Bauplan](https://docs.getorchestra.io/docs/integrations/bauplan)).
- **Azure DevOps needs an organisation as well as a repo path, and the path has two parts.** The
  repository source offers GitHub, GitLab, Bitbucket and Azure DevOps; on Azure DevOps the
  connection takes the organisation in its own field and the repository as `project/repository`,
  not the single `org/repo` string the other providers use -- a path copied over in the
  two-segment habit from GitHub names a project that doesn't exist. On the token path the PAT
  needs only the **Code (Read)** scope, and it has to be created for the organisation that holds
  the repo: Azure DevOps stops accepting tokens created for *all accessible organizations* on
  27 January 2027, so an existing connection on one of those tokens has a deadline on it and is
  worth re-minting per organisation before then rather than after it breaks
  ([Python](https://docs.getorchestra.io/docs/integrations/python),
  [dbt Core](https://docs.getorchestra.io/docs/integrations/dbt_core)).
- **GitHub Actions is the exception.** It has no Git-connection option, still requires a personal
  access token, and has its own GitHub Enterprise URL field (empty for github.com). Where the
  organisation enforces SAML SSO, that token must be authorised for the organisation or workflow
  runs fail with 403
  ([GitHub Actions](https://docs.getorchestra.io/docs/integrations/github_actions)).

### Linked Azure connections hand the task a token, not a secret

An **Azure** connection names a Microsoft Entra app and is meant to be linked to a Python or dbt
Core connection, so the task runs as that app. On the **federated credential** path there is no
stored secret at all: each task run is handed a short-lived token as
`AZURE__<CONNECTION_ID>__FEDERATED_TOKEN`, alongside `AZURE__<CONNECTION_ID>__CLIENT_ID` and
`AZURE__<CONNECTION_ID>__TENANT_ID`. That token is generated, not a field on the connection form,
so it is the one exception to reading linked-connection variable names off an integration's
**Authentication parameters** table. A connection on the **client secret** path gets no token and
exports `AZURE__<CONNECTION_ID>__CLIENT_SECRET` instead.

Orchestra deliberately does not set `AZURE_CLIENT_ID`, `AZURE_TENANT_ID` or
`AZURE_FEDERATED_TOKEN_FILE`, so `DefaultAzureCredential()` does not find the token and code that
relies on it fails to authenticate. Pass the three variables to `ClientAssertionCredential`
instead, one credential per linked connection. The token lasts the task's timeout plus 15 minutes
and is capped at 24 hours, so a task configured to run longer than a day loses its Azure access
part-way through. The integration is in beta and may not be enabled on an account. See
[Azure](https://docs.getorchestra.io/docs/integrations/azure) and
[linked connections](https://docs.getorchestra.io/docs/integrations/python#linked-connections).

### A linked Secret connection exports its keys verbatim, and a clash blocks the run

A **Secret** connection holds arbitrary key/value pairs for a credential that has no integration
of its own. It is `SECRET` in `IntegrationsEnum` with no `integration_job`, so it is something a
task links, never something a task runs, the same shape as `AWS_SECRETS_MANAGER` and
`AZURE_KEY_VAULT`. It is
the second exception to `<INTEGRATION>__<CONNECTION_ID>__<FIELD>`: each of its keys becomes an
environment variable of exactly that name, with no integration or connection-ID prefix, and every
value is masked in task logs the way an integration's secret fields are.

Because those names carry no connection ID, they are in practice the only linked-connection
variables that can collide -- and a collision is fatal rather than silent: **two linked
connections that set the same variable stop the task from starting**, so the run fails before any
code executes. That is the opposite failure mode to a deleted or undecryptable linked connection,
which is skipped and simply leaves its variables unset. Name a Secret connection's keys
specifically enough to stay unique across every connection linked to the same task, and don't
reuse a key name to override another connection's value. See
[linked connections](https://docs.getorchestra.io/docs/integrations/python#linked-connections)
(same section on [dbt Core](https://docs.getorchestra.io/docs/integrations/dbt_core#linked-connections)).

## Optional `configuration:` block (retries/timeout/concurrency)

```yaml
configuration:          # pipeline-level default; a task's own configuration: overrides it
  retries: 2             # integer
  retry_delay: 5         # integer MINUTES — not seconds, not a timedelta string. Max 120
  timeout: 3600           # integer seconds, 0..259200 (3 days)
  concurrency:
    max_active: 1          # integer >= 0, or ${{ ENV.VAR }}; null/omit = no limit
    on_limit: SKIP         # SKIP (default) | QUEUE | QUEUE_LATEST — only meaningful with max_active
```

`timeout` is counted from when the task run is **queued**, not from when it starts executing,
so queue time eats into it. Omitting it falls back to the organisation's own task timeout
limit — 6 hours by default. A task's own `timeout` can only bring that forward: the schema
accepts up to 259200 seconds, but a value above the organisation's limit won't extend it, and
raising the limit itself (up to 3 days) is an account-manager request. Convert a source
orchestrator's execution timeout and set it explicitly rather than relying on the default.
See [task timeouts](https://docs.getorchestra.io/docs/core-concepts/tasks#task-timeouts).

`max_active` can reference an environment variable (`${{ ENV.PIPELINE_CONCURRENCY }}`) so one
pipeline gets a different limit per environment — e.g. several parallel Slim CI runs in staging,
one at a time in production. See [pipeline concurrency](https://docs.getorchestra.io/docs/core-concepts/pipelines/pipeline-runs).

`on_limit` decides what happens to a run that arrives while the pipeline is already at
`max_active`. Orchestra never cancels an in-progress run to make room, whichever mode is set:

| `on_limit` | What happens to the waiting run |
|------------|---------------------------------|
| `SKIP` (default) | Created as `SKIPPED` and never starts. |
| `QUEUE` | Held as `QUEUED`; waiting runs start in arrival order as slots free. |
| `QUEUE_LATEST` | Only the newest waiting run is held; an already-waiting run is marked `SKIPPED` when a newer one arrives. |

Pick the mode from whether a delayed run still has work to do, not from how the source
orchestrator happened to behave. `QUEUE` fits one-run-per-event triggers (a sensor or webhook per
file landed), where every trigger does distinct work. `QUEUE_LATEST` fits refreshes where only the
latest state matters, and is the safer choice on a frequent cron: if runs outlast the interval,
`QUEUE` grows an unbounded backlog while `QUEUE_LATEST` keeps at most one run waiting. `SKIP` fits
a run that is pointless once it can't start immediately.

Queueing adds a `QUEUED` pipeline-run status, so anything that enumerates or asserts on run
statuses needs to allow for it. Other queue behaviour worth knowing before recommending `QUEUE`:

- Each environment — and, for Git-backed pipelines, each branch — has its own queue, the same
  scope `max_active` is counted over.
- A run that waits 24 hours without starting expires and is marked `SKIPPED`.
- Pausing a pipeline marks its waiting scheduled, sensor, trigger-event and webhook runs `SKIPPED`.
- A queued run uses the pipeline version current when it *starts*, not when it was queued, unless
  the trigger pinned a version or Git commit. Don't queue behind a deploy and expect the old
  definition.
- When a pipeline trigger task starts a child run that queues, the child's wait counts against the
  parent task's `timeout`, so the parent needs a timeout that covers the wait.
- A pipeline that triggers *itself* is skipped rather than queued at the limit, since the child
  would wait on a slot its own parent holds. Longer cycles (A triggers B triggers A) aren't
  detected — the run sits `QUEUED` until the 24-hour expiry skips it, which then fails the parent
  task. Don't convert a cyclic trigger graph to `QUEUE`.

See [what happens when the concurrency limit is reached](https://docs.getorchestra.io/docs/core-concepts/pipelines/pipeline-runs#what-happens-when-the-concurrency-limit-is-reached).

`retry_delay` is minutes despite sources like Dagster/Airflow/Prefect typically expressing retry
delay in seconds — convert and round up, and clamp to 120 if the source value is larger.

## Variable syntax

- Environment / connection refs: `${{ ENV.VAR_NAME }}`. `LIST` and `DICT` environment variables
  also take `${{ ENV.TARGETS.eu }}` / `${{ ENV.TARGETS['eu'] }}` and `${{ ENV.REGIONS[0] }}`; the bare
  reference renders the whole value as JSON ([environments](https://docs.getorchestra.io/docs/core-concepts/environments))
- Pipeline inputs: `${{ inputs.param_name }}`
- Matrix vars: `${{ MATRIX.key }}`
- Orchestra system: `${{ ORCHESTRA.TASK_RUN_ID }}`, `${{ ORCHESTRA.CURRENT_TIME }}`
- Task outputs: `${{ ORCHESTRA.PIPELINE_RUN_TASKS['task-name'].OUTPUTS['results'] }}`

## Optional top-level sections

**Schedule (six-field cron, minute-first — not standard seconds-first Quartz):**
`minute hour day-of-month month day-of-week [year]`, e.g. `0 8 ? * * *` = 8:00am daily. Confirmed
empirically against `validate_pipeline` — an out-of-range value in field 1 errors as "Invalid
minute value," field 2 as "Invalid hour value," not seconds/minutes as a literal Quartz reading
would suggest.

```yaml
schedule:
- name: Daily 8am
  cron: 0 8 ? * * *
  timezone: UTC
  environment: null
  branch: null
```

A non-UTC `timezone` is evaluated in that zone, so the schedule holds its **local** time across a
daylight-saving change — `0 8 ? * * *` in `Europe/London` runs at 08:00 in both GMT and BST, and
UTC (the default) is unaffected. The two clock-change days are where that bites, and neither shows
up as a failure:

- **Clocks forward:** a local time that doesn't exist that day is **skipped** — an 01:30
  `Europe/London` schedule has no run on the last Sunday in March.
- **Clocks back:** a local time that happens twice runs **once**, not twice.

Later runs just resume at the usual local time; the skipped one is not made up. So a daily job
pinned inside the clock-change hour silently loses a day once a year — if the run matters (a
reconciliation, a load something downstream waits on), schedule it outside that hour rather than
relying on a retry to cover it. Worth checking first when a user reports "one run went missing"
on a non-UTC schedule
([cron schedules](https://docs.getorchestra.io/docs/core-concepts/triggers/cron#daylight-saving-time)).

**Inputs:**

```yaml
inputs:
  param_name:
    type: string            # string | number | boolean | dict | list
    default: 'default value'
    options: ['default value', 'other']   # optional, string inputs only
```

`options` gives a dropdown of values in the run dialogue and trigger panels. It is a suggestion,
not a constraint: unlisted values still run. Validation requires at least one unique option, and a
literal `default` must be one of them (an expression default like `${{ ENV.X }}` is exempt). See
[inputs](https://docs.getorchestra.io/docs/core-concepts/variables/inputs).

**Input sets:**

`input_sets` is a top-level key holding named, partial sets of input values. A trigger names one
with `input_set`, and the set fills every input that run doesn't supply itself. Reach for it
instead of cloning a pipeline per environment or retyping the same values on each run.

```yaml
inputs:
  warehouse:
    type: string
    default: DEV_WH
  full_refresh:
    type: boolean
    default: false

input_sets:
  prod:                     # names: letters, digits, _ and -, matched exactly
    warehouse: PROD_WH      # keys must be declared inputs; a set is partial
  backfill:
    full_refresh: true

schedule:
- name: Nightly prod
  cron: 0 2 ? * * *
  input_set: prod
  run_inputs:
    full_refresh: true      # beats the set, for this trigger only
```

`input_set` is accepted on `schedule` entries, `sensors`, `trigger_events` entries, the `webhook`
block, and the `TRIGGER_PIPELINE` task's parameters. Outside the YAML, the same choice is
`inputSet` in the start-pipeline API body and a webhook request body, `--input-set` on
`orchestra pipeline run` / `orchestra pipeline build`, and `input_set` on the `run-pipeline`
GitHub Action (v1.9.0+).

Per input, the first source with a value wins -- a run uses **at most one** set, and sets never
combine:

1. Values supplied by the run itself -- run dialogue entries, API `runInputs`, a trigger's own
   `run_inputs`, or sensor outputs mapped with `map_outputs`.
2. The named input set.
3. The input's own `default`.

Four things catch authors out:

- **A set is not an environment.** `input_sets` only fills inputs; credentials, connections and
  `${{ ENV.* }}` come from the environment, and the two are chosen separately. Running in the
  production environment does **not** apply a set called `prod` -- name both. An environment can
  restrict which sets its runs may use (`allowedInputSets`) and preselect one, but the
  preselection only reaches the Run dialogue, never the API, CLI, Action or a trigger.
- **A missing set fails, it doesn't fall back to defaults.** A name the version or branch being run
  doesn't declare is rejected with `400` and no run is created (API, CLI, Action, run dialogue), or
  fails the run immediately when a trigger supplied it.
- **A schedule stores the set name at publish time.** Renaming or removing a set breaks its
  scheduled runs until the pipeline is republished.
- **Two places can name a set for the same run.** When a parent fires a child with a
  `TRIGGER_PIPELINE` task and the child also has a `trigger_events` entry matching that parent, the
  task's `input_set` wins over the entry's. Put the set on the task when the parent decides which
  one to use, and on the child's `trigger_events` entry when the child does -- naming it in both
  places means the child's entry is silently ignored
  ([pipeline triggers](https://docs.getorchestra.io/docs/core-concepts/triggers/pipeline)).
- **A rerun replays the original run's resolved values** and does not re-apply the set, so editing
  a set afterwards doesn't change what a rerun of an earlier run uses.

Validation at save time: every key in a set is a declared input; each value matches that input's
`type` and, for a `string` input with `options`, is one of them (expressions are exempt, being
runtime-resolved); every trigger's `input_set` names a set declared in the same pipeline; and no
two set names differ only by case. See
[input sets](https://docs.getorchestra.io/docs/core-concepts/variables/inputs#input-sets).

**Webhook:**

```yaml
webhook:
  enabled: false
```

The webhook endpoint accepts **any** JSON body, so a third-party event you can't reshape is a
valid trigger. A body that doesn't match Orchestra's start-pipeline format doesn't fail — the
run starts with default options (default environment, branch, commit, all tasks, default
inputs) and the mismatch is reported in the response's `requestBodyMessage` /
`requestBodyErrors`. That silent fallback is the trap worth warning a user about: a mistyped
option such as `env` instead of `environment` starts a run that quietly ignores it, so check
`requestBodyErrors` when a run didn't use the options that were sent. Invalid JSON is the one
hard failure (`422`, no run). A body over 64 KiB still runs but isn't stored.

Either way the whole body is available as `${{ outputs.payload }}` in the webhook trigger's run
inputs, so map it to pipeline `inputs` to use it — `${{ outputs.payload }}` for the whole body,
`${{ outputs.payload['event'] }}` for one field, `${{ outputs.payload['meta']['rows'] }}` for a
nested one. Mapped inputs are then read as `${{ inputs.event_name }}` anywhere an input works,
including task conditions. `${{ outputs.payload }}` is **only** valid in that trigger's run
input mapping — there is no way to read the payload from a task parameter directly. See
[webhook triggers](https://docs.getorchestra.io/docs/core-concepts/triggers/webhook#mapping-the-payload-to-run-inputs).

**Trigger events -- `type: pipeline` and `type: task`:**

`trigger_events` entries start this pipeline off another pipeline's activity. `type: pipeline`
fires when that pipeline's whole run finishes; `type: task` fires as soon as one named task in it
finishes, while the rest of that pipeline is still running. Entries are OR-ed, including across
the two types, and the same task can trigger any number of pipelines.

```yaml
trigger_events:
- type: task
  pipeline_id: <uuid of the pipeline holding the task>   # UUID only -- no alias, no '*'
  task_id: load_orders
  statuses: [SUCCEEDED, WARNING]    # SUCCEEDED|WARNING|FAILED|CANCELLED|SKIPPED; default SUCCEEDED+WARNING
  input_set: staging                # optional
  run_inputs:
    upstream_task_run_id: ${{ outputs.task_run.task_run_id }}
    upstream_status: ${{ outputs.task_run.status }}
```

`pipeline_id` is the one field that behaves differently from a `type: pipeline` entry: it takes
the UUID of a pipeline in the same Orchestra account only, where a pipeline trigger also accepts
an alias or `*`. So a task trigger can't be written against a pipeline that doesn't exist yet,
there is no "any pipeline" form, and it can't reach a task in another account.

**Neither identifier is validated when you save.** `task_id` is matched exactly against the task
in `pipeline_id`, and Orchestra doesn't check that such a task exists, so a trigger with a typo'd
or renamed `task_id` saves cleanly and then simply never fires. There is no error to find
afterwards — a trigger that produces no runs is the only symptom. Check the `task_id` against the
upstream pipeline's YAML when you write it, and check it again whenever that pipeline's tasks are
renamed.

A `type: pipeline` entry's `pipeline_id` takes three forms -- a UUID, `*` for any pipeline, or the
upstream pipeline's **alias**:

```yaml
trigger_events:
- type: pipeline
  pipeline_id: daily_ingest         # UUID, '*', or an alias
  statuses: [SUCCEEDED]             # default SUCCEEDED+WARNING
```

**Reach for the alias when the same pipeline file is deployed to more than one Workspace.** An
alias is unique within a Workspace and the same across Workspaces, where a UUID is not, so one
file triggers off the right upstream pipeline in development and in production without being
edited per Workspace -- the reason to prefer it over hard-coding a UUID. Aliases are letters,
digits and underscores only (up to 255 characters); no hyphens, unlike `input_sets` names.

An alias is resolved when the upstream run **finishes**, not when the trigger is saved, so an
entry may name a pipeline that doesn't exist yet -- useful when a Workspace is stood up in pieces,
and the reason a misspelt alias is accepted at save time and then simply never fires, the same
failure mode as a typo'd `task_id` above. A UUID has to exist already.

An alias is set once and can't be changed afterwards. A pipeline created without one can be given
one with `PUT /pipelines/{pipeline_id_or_alias}/alias`: `409` if that pipeline already has a
different alias, `400` if another pipeline in the Workspace holds that alias or if setting it
would close a trigger loop
([pipeline aliases](https://docs.getorchestra.io/docs/core-concepts/pipelines#what-is-a-pipeline-alias),
[triggering on a pipeline alias](https://docs.getorchestra.io/docs/core-concepts/triggers/pipeline#triggering-on-a-pipeline-alias)).

Five behaviours decide whether an entry fires when an author expects it to:

- **Only the final attempt counts.** A failure a later retry recovers from never fires a trigger
  waiting on `FAILED` -- the same rule as the `ORCHESTRA_TASK_STATUS` sensor, and the same reason
  not to build failure handling on it.
- **A matrix task is one status** for the whole Task Group, so the trigger fires once every
  iteration has finished, not per iteration.
- **A matrix task is named by its own `task_id`** — the task's ID inside the Task Group, such as
  `dbt_run`. Not the Task Group's ID, which has no task run of its own, and not the ID of a single
  iteration, which Orchestra builds from that iteration's matrix value. Both of those save without
  complaint (nothing validates `task_id`) and never fire.
- **Partial reruns don't fire.** Rerunning selected tasks without their downstream tasks leaves
  their task triggers unfired, matching how pipeline triggers treat partial runs.
- **`SKIPPED` means skipped during a run** -- a false condition, or a dependency that failed. A
  task that never starts doesn't count: one left out of a partial rerun, or any task of a run
  skipped before it starts, such as at a concurrency limit.

Saving is rejected if the trigger would let a pipeline trigger itself, directly or round a longer
cycle through other pipelines -- a task trigger counts as a trigger from the task's pipeline. The
check doesn't care how the pipelines are named: a loop closed by alias is rejected exactly as one
closed by UUID, and so is attaching an alias that would close one.

`run_inputs` on a task trigger can read two objects: `${{ outputs.task_run }}`, the task run that
fired it (same fields as the `ORCHESTRA_TASK_STATUS` sensor's output -- `task_run_id`, `task_id`,
`status`, `message`, `attempt_number`, `started_at`, `completed_at`), and
`${{ outputs.pipeline_run }}`, its pipeline run as it was when the triggered run started -- not as
it was when the task finished -- whose `run_status` is usually still `RUNNING`, since the rest of
that pipeline may not have finished. Don't treat that snapshot as the upstream run's final state;
if the triggered pipeline needs that, wait for the run itself with a `type: pipeline` entry or an
`ORCHESTRA_PIPELINE_STATUS` sensor. As with any
trigger, required inputs with no default have to be supplied here or the run has nothing to fill
them with ([task triggers](https://docs.getorchestra.io/docs/core-concepts/triggers/task)).

**Task trigger or `ORCHESTRA_TASK_STATUS` sensor?** Both react to one task in another pipeline.
Default to the task trigger: it fires the moment the task finishes and there is no polling window
to size. Reach for the sensor only when you need something it has and the trigger doesn't --
waiting inside a scheduled window with a timeout, requiring several checks to pass together (tasks
in more than one pipeline), or `check_latest_run: true` to match a task run that finished before
the wait started.

**Sensors -- waiting on one task rather than a whole pipeline:**

`ORCHESTRA_TASK_STATUS` (integration `ORCHESTRA`) waits for a single task in another pipeline,
where `ORCHESTRA_PIPELINE_STATUS` waits for that pipeline's whole run. Reach for it when the
downstream work needs one upstream task and shouldn't sit behind the rest of its pipeline *and*
needs something a `type: task` trigger event can't do -- a scheduled window with a timeout,
several checks passing together, or `check_latest_run`. Otherwise the task trigger above is the
simpler mechanism for the same dependency.

```yaml
sensors:
  orders_loaded:
    name: Orders loaded
    cron: 0 6 ? * * *
    timezone: UTC
    timeout_mins: 180
    checks:
      load_orders_succeeded:
        integration: ORCHESTRA
        sensor_type: ORCHESTRA_TASK_STATUS
        parameters:
          pipeline_id: <uuid of the pipeline holding the task>
          task_id: load_orders
          statuses: [SUCCEEDED, WARNING]   # SUCCEEDED|WARNING|FAILED|CANCELLED|SKIPPED
          check_latest_run: false          # default
        map_outputs:
          upstream_status: "${{ outputs.task_run.status }}"
```

Three behaviours decide whether a check fires when an author expects it to:

- `check_latest_run: false` (the default) only counts runs of that task which **finished after the
  sensor started**. `true` reads the task's most recent run even if it finished beforehand, and
  keeps polling an unfinished one until it completes or the sensor times out.
- **Only the final attempt counts.** A failure that a later retry recovers from never satisfies a
  check waiting on `FAILED`, so don't build failure-handling on the assumption that it will.
- **A matrix task is read as one status** across the whole Task Group rather than per iteration, so
  the check passes only once every iteration has finished.

The matched run is output as `task_run`, and `map_outputs` is the only way to read it -- map the
fields into pipeline `inputs` (`${{ outputs.task_run.<field> }}`), then use them as
`${{ inputs.<name> }}`. Required inputs with no default have to be supplied this way, or a run the
sensor triggers has nothing to fill them with
([Orchestra task sensor](https://docs.getorchestra.io/docs/core-concepts/triggers/sensors/orchestra-task)).

**Alerts:**

```yaml
alerts:
- name: On Failure
  statuses: [FAILED, RUNNING_TIMEOUT]
  destinations:
  - integration: SLACK
    destination: '#data-alerts'
```

A destination's `integration` is one of `EMAIL`, `DATADOG`, `GOOGLE_CHAT`, `MICROSOFT_TEAMS`,
`PAGER_DUTY`, `SLACK`, `TELEGRAM`, `WEBHOOK`, `ZOOM`. `SLACK` and `EMAIL` address the target with
`destination` (a channel or an address); most of the rest name a connection with `connection_id`
and take no `destination`. `TELEGRAM` is the exception that needs both.

`GOOGLE_CHAT` posts to a Google Chat space through that space's incoming webhook, so the space is
fixed by the connection, not by `destination` -- a second space means a second connection listed as
its own destination, not a `destination` value
([Google Chat alerts](https://docs.getorchestra.io/docs/core-concepts/alerting/google-chat)).
The integration is in beta and may not be enabled on an account, and it is an alerting destination
only: `GOOGLE_CHAT` is in `IntegrationsEnum` but has no `integration_job`, so it is a valid
destination and never a task. A pipeline that needs to *post* a message as a step of its own wants
a different integration. Its connection authenticates with
the space's webhook URL, which carries a token: treat it as a credential, and expect a Workspace
admin to have allowed incoming webhooks before the connection can be created at all. See
[Google Chat](https://docs.getorchestra.io/docs/integrations/google_chat).

`TELEGRAM` takes both fields: `connection_id` names the connection holding the bot token, and
`destination` is the chat to post in. One connection is one bot and that bot can post to any
number of chats, so several chats means several destinations sharing one `connection_id` -- the
opposite of the `GOOGLE_CHAT` rule above. A public channel can be addressed by username
(`@my_alerts_channel`); a private channel, group or supergroup needs its numeric ID, which for
supergroups and channels is negative and starts with `-100` -- quote it, or YAML reads it as a
number. Two failures are worth recognising on sight rather than debugging as credentials: *chat
not found* means the bot was never added to that chat (as an administrator with **Post messages**
for a channel, as a member for a group), not a bad token; and alerts that stop dead after a group
was upgraded to a supergroup are the chat ID having changed, which the error message gives you --
update the destination's `destination`, don't re-create the connection. The integration is in
beta and may not be enabled on an account. See
[Telegram alerts](https://docs.getorchestra.io/docs/core-concepts/alerting/telegram).

`ZOOM` posts to one Zoom Team Chat channel through that channel's incoming webhook, so like
`GOOGLE_CHAT` the channel is fixed by the connection and a second channel means a second
connection listed as its own destination. The pipeline builder doesn't list Zoom yet, so YAML is
the only way to configure a Zoom alert -- don't send a user to the alerts dialog for it. Like
`GOOGLE_CHAT` it is in `IntegrationsEnum` with no `integration_job`, so it is a destination and
never a task, and it is in beta. The webhook belongs to the channel and is created from inside
Zoom with the Incoming Webhook app's slash commands, not from Orchestra, so the two ways a
working Zoom alert goes quiet are both on the Zoom side and neither is a pipeline fault:
`/inc regenerate` issues a fresh verification token and leaves the connection holding a stale
one, and `/inc disconnect` removes the webhook so every alert through it fails. Read Zoom alerts
that stopped arriving while the pipeline itself still runs as one of those two before touching
the alert config -- the fix is the new token on the existing connection, or re-connecting the
channel, not a second destination. A channel that never received anything at all is the
different problem of the Incoming Webhook app not being added or admin-approved on the Zoom
account, which is what makes `/inc connect` appear to do nothing. See
[Zoom alerts](https://docs.getorchestra.io/docs/core-concepts/alerting/zoom) and
[Zoom](https://docs.getorchestra.io/docs/integrations/zoom).

Live dbt Core model alerts -- the ones sent while the task is still running -- need a Slack alert
on the **dbt Core Task itself**. A pipeline-level alert doesn't send them: it covers the alert when
the run finishes, which either scope can send. dbt `meta` (`channel`, `owner`, `team_owner`,
`subscribers`) only redirects and tags an alert an `alerts` block already produces -- it never
creates one -- so a project with `meta` configured and no task-level alert gets nothing in flight.
Put the alert on the task when the user wants to hear about a model as it fails
([live alerts during a dbt Core task run](https://docs.getorchestra.io/docs/guides/dbt-core/orchestra-setup#live-alerts-during-a-dbt-core-task-run)).

The same `meta` keys also route **incidents**, which is a different mechanism from the `alerts`
block and lives on the monitor rather than in the YAML. A monitor with the dbt-meta setting on
takes its assignee from `owner`, its subscribers from `team_owner` and `subscribers` combined,
and its Slack channel from `channel`, instead of the fixed values on the monitor; `tags` are
ignored. Routing is per **incident**, not per failing model: the model that opens an incident
sets its assignee and subscribers, and models that join afterwards do not change them. Two
things to keep straight when recommending it: the model's `channel` is alerted **as well as**
the monitor's own, not instead of it, and `meta` names only the channel -- the Slack connection
still comes from the monitor's destination or the pipeline's, so that connection has to be able
to post there. Only dbt failures have a model behind them, so every other event on that monitor
uses the monitor's own values -- which a monitor configured through the form does not have,
because it saves none while the setting is on. Mixing dbt and non-dbt events on one monitor is
therefore a reason to set it up through the API, or to split the monitor
([route incidents from dbt meta](https://docs.getorchestra.io/docs/core-concepts/incidents/route-from-dbt-meta)).

Because routing follows the model that opened the incident, the monitor's **Group by** decides
whether per-model ownership reaches anyone at all. Check it before recommending the setting:

| Group by | Incidents from one run | Assignee and subscribers |
| --- | --- | --- |
| **Asset** | one per failing model | each model's own `meta` |
| **Downstream dbt models** | one per unrelated failure; a model up to two levels downstream of a failed one joins that model's incident | the `meta` of the model that opened it |
| **Task** | one for the whole dbt task | the `meta` of the first model to fail |

So dbt-meta routing on a monitor grouping by **Task** sends every failure in the task to the
first model's owners: the setting reads as on while ownership goes nowhere. Recommend **Asset**,
or **Downstream dbt models** where a failure and its knock-on failures belong on one incident.
Downstream grouping uses lineage stored from previous runs, and a failure joins while the
incident is open, in a later run as well as the one that opened it -- so a parent failing after
its child already has an incident opens its own, the child's incident covering only the child
and what is downstream of it.

Getting each model's owners tagged in that model's channel needs the **failure alert on the dbt
task** described above as well, since that alert is what produces the per-model message as each
model fails. Without it the incidents get only the pipeline-level alert, which covers the whole
run. One task-level alert, two separate reasons to recommend it.

Meta values are validated one at a time, which is what to check when reviewing a project: a
subscriber that is not an email or Slack group is dropped and the rest kept, a Slack group ID is
tagged without Orchestra checking it exists, and an `owner` is assigned as long as it is a valid
email even if nobody in the account has it. If `owner` is a list, the first valid **email** in it
is used -- a Slack group there is skipped, so team-level ownership belongs in `team_owner`.

`max_live_alerts` (integer 1–50, default 1) on an alert raises how many in-flight dbt Core
model-failure alerts each Slack channel gets per task run. It doesn't cap alerts sent when a task or
pipeline finishes ([alerting](https://docs.getorchestra.io/docs/core-concepts/alerting)).

A live alert carries the level dbt gave that result, so dbt's `warn-error` setting changes both the
alert and the task outcome: a warning dbt escalates to an error -- a source past its `warn_after`
threshold, say -- is sent as a failure and fails the dbt Core Task. Don't treat a warn-level
threshold as non-breaking without checking whether the project runs with `warn-error`
([live alerts during a dbt Core task run](https://docs.getorchestra.io/docs/guides/dbt-core/orchestra-setup#live-alerts-during-a-dbt-core-task-run)).

On a `WEBHOOK` destination, `destination` is a **path appended to the connection's base URL**, not a
URL in its own right -- `connection_id` names the connection holding the base URL and the auth.
Leave `destination` out entirely when the base URL is already the endpoint to call; putting the full
URL there appends it to the base URL instead of replacing it. The UI prints the resolved address
under the field, which is the quickest way to check a path templated from an env var or input.

Two things let a broken webhook destination stay quiet. Saving a webhook connection **doesn't call
the endpoint** -- Orchestra requests the URL only when an alert fires -- so a connection that saved
without a `Failed` status is no evidence the address resolves or accepts a `POST`. And the base URL
has to be `https://`: Orchestra won't redirect an `https://` request down to `http://`, so an
endpoint served only over plain HTTP is never reached. Prove a new destination with a real alert
rather than reading the saved connection as confirmation
([webhook alerts](https://docs.getorchestra.io/docs/core-concepts/alerting/webhook)).

**Pausing:**

`paused: true` on a task or task group keeps it in the pipeline without running it. Downstream tasks
run as if it weren't there. A condition never sees `"PAUSED"`: a paused task reports `"SUCCEEDED"`
(or `"SKIPPED"` if it wouldn't have run), and `validate_pipeline` rejects a condition that compares
against `"PAUSED"` ([pausing tasks](https://docs.getorchestra.io/docs/core-concepts/tasks/pausing-tasks)).

**Anomaly detection:**

Flags a pipeline, task, or dbt operation whose duration deviates from its own historical
baseline (median of its last up-to-100 successful/warning runs, same environment, last 30
days -- at least 10 qualifying runs are required before any baseline exists, and no anomaly
can fire before then). No UI control -- git-backed YAML only.

```yaml
anomalies:                                   # pipeline level
- type: pipeline_duration_above_baseline     # default if `type` omitted -- see warning below
  percentage_above_baseline: 20              # 1-1000, default 20
  destinations:                              # optional, same shape as `alerts` destinations
  - integration: SLACK
    destination: '#data-alerts'
```

```yaml
tasks:
  <task_id>:
    anomalies:                               # task level, nested under the task
    - type: task_duration_below_baseline     # 1-99, default 75; explicit `type` required
      percentage_below_baseline: 75
```

```yaml
tasks:
  <task_id>:
    anomalies:                               # operation level (a dbt node), also nested under the task
    - type: operation_duration_above_baseline
      percentage_above_baseline: 20
      operation_types: [MATERIALISATION]     # TEST nodes are excluded unless added here
      operation_names: ["fct_*", "dim_*"]
      max_anomalies: 20
```

- Six `type` values: `pipeline_duration_above_baseline` / `pipeline_duration_below_baseline`
  (pipeline level only); `task_duration_above_baseline` / `task_duration_below_baseline`;
  `operation_duration_above_baseline` / `operation_duration_below_baseline` (dbt Cloud/Core
  tasks only -- an "operation" is a dbt node).
- `type` defaults to the above-baseline variant when omitted, so a below-baseline block must
  set `type` explicitly or it silently behaves as above-baseline instead.
- `min_baseline_seconds` (default `0`) floors the baseline -- no anomaly fires if the computed
  median comes in below it.
- Best suited to runs over ~10 minutes; short/fast tasks are too noisy run-to-run to be a
  useful signal in either direction.
- Operation-level detection also needs each dbt model opted in via `meta`
  (`orchestra_anomaly_detection: true`, with optional `orchestra_anomaly_percentage_above_baseline` /
  `_percentage_below_baseline` / `_min_baseline_seconds` / `channel` overrides) -- see the dbt Cloud
  / dbt Core integration docs. Don't add an `operation_*` block unless the user also wants (or
  already has) that dbt-side opt-in.
- Operation blocks take no `destinations` of their own -- they notify through the task's `alerts`
  block instead.

**Matrix (parallel tasks):**

```yaml
matrix:
  inputs:
    connectors:
    - conn_1
    - conn_2
```

Reference matrix values in task parameters as `${{ MATRIX.connectors }}`. Matrix tasks run in
parallel by default; add `sequential: true` under `matrix` to run them one after another instead
(e.g. to chain repeated linear flows without hand-writing a task per repetition).

A sequential matrix stops at the first bad iteration: when one of its tasks fails or is cancelled,
every task in every later iteration is skipped. `continue_on_error: true` under `matrix` starts the
next iteration once the previous one finishes whatever its outcome, so the whole list gets its
turn. It applies to sequential matrices only -- it does nothing on a parallel one, whose iterations
never waited for each other. Reach for it when the iterations are independent (a region, tenant or
connector each) and the user would rather have the failure reported than lose the rest of the list;
leave it off when a later iteration builds on an earlier one's work, where carrying on just makes
more mess to unpick. An iteration skipped by its own condition isn't a failure, so the matrix
carries on past it either way
([Task Groups](https://docs.getorchestra.io/docs/core-concepts/tasks/task-groups)).

## OML (`.oml`)

[OML](https://docs.getorchestra.io/docs/core-concepts/pipelines/oml) is Orchestra's recommended
format for pipelines authored in an editor rather than the UI. It describes the same `version` /
`name` / `pipeline` model as YAML, so everything above applies unchanged. What differs is the
tooling: the editor extension and `orchestra-lang` also check task dependencies, expressions,
sensor expressions, anomaly thresholds, cron and per-job parameters, which a JSON Schema can't.

Match whatever the repo already uses. Write `.oml` when the user asks for it or the repo already
has `.oml` pipelines. Existing YAML pipelines keep working, so don't convert them unprompted.

Syntax differences to know before editing an `.oml` file:

| Syntax | Meaning |
|---|---|
| `.` | Closes the current block — optional, but emitted by the formatter and by Orchestra |
| `=` | Closes the current list |
| `<>` | Empty list, where YAML uses `[]` |
| `%sql` … `%%` | Embed block holding code in the named language (also `%python`, `%bash`, `%json`, `%yaml`) |

The trap is quoting: OML is a superset of JSON, not of YAML, so an unquoted string must start with
a letter or `_`. Values YAML lets you leave bare — cron expressions, UUID-shaped task IDs, dbt
commands, URLs — have to be quoted. Whitespace isn't structural, so a stray indent can't silently
re-parent a task the way it can in YAML.

## Validation

After writing or editing a file, validate it with the tool that matches its extension.

For `.yml` / `.yaml`:

```bash
orchestra-cli pipeline validate <path/to/pipeline.yml>
```

For `.oml`, use the `orchestra-lang` package (imported as `oml_lang`). It runs the same checks as
the editor extension and needs no API key or network access:

```bash
pip install orchestra-lang
```

Report each entry of `oml_lang.analyze(source).errors()` with its line and column. Don't run
`orchestra-cli pipeline validate` on an `.oml` file: the CLI accepts the `.oml` extension but
reads it as YAML, so OML block terminators (`.`) and embeds (`%sql ... %%`) fail with an
`Invalid YAML` error. See
[Pipeline Validation](https://docs.getorchestra.io/docs/git-control-and-ci-cd/ci-cd/validation).

CLI commands are `noun verb` (`orchestra pipeline validate`, `orchestra pipeline import`,
`orchestra pipeline run`). The old flat names (`orchestra validate`, `orchestra import`,
`orchestra run`, `orchestra create-pipeline`, `orchestra update-pipeline`,
`orchestra delete-pipeline`, `orchestra fetch-pipelines`) still work as hidden aliases, so
existing scripts keep running — but write the noun/verb form in anything new, and don't
"fix" a legacy name you find in a working CI config. See the
[Orchestra CLI](https://docs.getorchestra.io/docs/git-control-and-ci-cd/orchestra-cli).

CLI commands that call the API need to know which workspace to act in. A workspace API key
belongs to one, so it needs nothing else; a personal
[user API key](https://docs.getorchestra.io/docs/organisation-settings/user-api-keys) or a
[service account](https://docs.getorchestra.io/docs/organisation-settings/service-accounts) key
can cover several, and those commands fail up front unless the workspace is named with
`--account-id` or the `ORCHESTRA_ACCOUNT_ID` environment variable. The flag wins over the variable, and both win
over the workspace saved by `orchestra accounts use`. Signing in with `orchestra login` takes
precedence over any key, so a key is only used when nobody is signed in. `pipeline validate`
itself needs no credential at all — reach for a key only for the commands that talk to the API.

For `ORCHESTRA_API_KEY` in CI, recommend a **service account** key over a user key: a user key is
revoked when its owner leaves or loses access to the workspace, which breaks the pipeline for
reasons that have nothing to do with the pipeline. Service account keys are read-only or
read-and-write, so a job that only runs `pipeline get` or `pipeline list` can hold a read-only
one, while anything that imports, updates or runs a pipeline needs read-and-write. They also
expire after 30, 90 or 365 days, so a CI job that authenticated yesterday and fails on
authentication today is a key to rotate rather than an outage. Service accounts are a Scale Up
and Enterprise feature — on other plans the workspace API key is still the answer for CI, so
check the plan before telling a user to create one. See
[Service Accounts](https://docs.getorchestra.io/docs/organisation-settings/service-accounts).

Prefer MCP `validate_pipeline` when the Orchestra MCP server is connected and you need to
validate without a local CLI install. It takes the definition as JSON, so convert an `.oml` file
with `oml_lang.to_json` first.

With the `orchestra` plugin installed, YAML validation happens on its own: a `PostToolUse` hook
validates any `.yml` / `.yaml` pipeline you write against `/pipelines/schema` and reports the
errors back immediately. Neither an API key nor a CLI install is required. Set `ORCHESTRA_API_KEY`
to also have integration connection references checked — and `ORCHESTRA_ACCOUNT_ID` as well if
that key covers several workspaces, so the check knows which one to look the connections up in.
The hook doesn't cover `.oml`, so validate those yourself with `orchestra-lang`.

### Common validation errors

| Error type | Fix |
|---|---|
| Missing required field | Add the field with a sensible value or placeholder |
| Invalid integration name | Correct spelling (all caps); see integration table |
| Invalid job type | Match `integration_job` to the integration |
| Unknown parameter | Remove or rename to match the integration schema |
| Invalid `depends_on` reference | Referenced ID must exist at the correct level (task vs task group) |
| YAML syntax error | Fix indentation, quoting, or structure |
| Invalid cron expression | Six fields, minute-first: `0 8 ? * * *` (not seconds-first Quartz) |
| `tags` on a task group (`extra_forbidden`) | `TaskGroupModel` has no `tags` field — confirmed live against `/pipelines/schema`. Put `tags:` on each task, never on the stage wrapping it |
| `environment_variables` as a YAML mapping (`Input should be a valid string`) | On `DBT_CORE_EXECUTE`, `PYTHON_EXECUTE_SCRIPT` and other tasks that take it, `parameters.environment_variables` must be a JSON string, not a mapping — confirmed live against `validate_pipeline`. Write `environment_variables: '{"KEY": "${{ inputs.x }}"}'` |
| Invalid threshold expression (e.g. on `SNOWFLAKE_RUN_TEST`) | `error_threshold_expression` / `warn_threshold_expression` need a single-character comparator (`=`, `>`, `<`, `>=`, `<=`, `!=`) + a non-negative integer — confirmed live: `'== 0'` is rejected, `'= 0'` is accepted. Python-style `==` doesn't work here |

Re-run validation after each fix. Cap remediation at around 5 attempts — patch only what the
latest errors report rather than regenerating from scratch each time; if still failing after 5,
present the YAML with the remaining errors listed instead of continuing indefinitely.

### Runtime substitution gotcha

`${{ ... }}` substitutions (`${{ inputs.x }}`, `${{ ORCHESTRA.PIPELINE_RUN_TASKS[...].OUTPUTS[...] }}`)
are inserted as raw text with no escaping for whatever syntax surrounds them. A JSON-shaped output
substituted into a quoted string breaks on the first internal `"`. When a substituted value could
itself contain the quote character wrapping it (JSON-shaped values are the common case), wrap it in
Python triple-quotes instead — `json.loads("""${{ ... }}""")` — rather than single/double quotes.
There's no triple-quote equivalent for JSON-typed parameters like `environment_variables`; avoid
routing a quote-containing value through those, and substitute it directly in a `code:`/`command:`
block instead.

## User handoff

Report: file path, stage → task structure, connections or env vars to configure in the
Orchestra UI, and any placeholder values (for example `your_connector_id`) still to replace.
