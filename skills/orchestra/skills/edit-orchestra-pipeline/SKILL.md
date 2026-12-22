---
name: edit-orchestra-pipeline
description: >
  Create or edit, validate, and remediate Orchestra pipeline definitions, as YAML or OML. Use when
  asked to build or create a new pipeline, add tasks to an existing pipeline, fix pipeline
  validation errors, or author Orchestra workflow definitions from a description. Trigger on
  phrases like "create a pipeline", "build me a pipeline", "add a dbt task", "write orchestra
  yaml", "write orchestra oml", "fix validate errors", or when editing `.yml`, `.yaml` or `.oml`
  files under orchestra/ or similar pipeline directories.
---

# Create or Edit an Orchestra Pipeline

Author or update an Orchestra `version: v1` pipeline definition — YAML or
[OML](https://docs.getorchestra.io/docs/core-concepts/pipelines/oml) — validate it, and fix
validation errors.

## Context and tools

This skill runs either inside an Orchestra agent runtime or in an editor agent (Claude Code,
Cursor) with the orchestra plugin. Use what the session gives you:

- **Orchestra MCP**: use these tools to read pipelines and runs
  (e.g. `pipeline_context`, `get_pipeline`, `list_pipeline_runs`), discover the account's
  integrations and connections, and create/update/validate pipelines (`validate_pipeline`,
  `create_pipeline`, `update_pipeline`). List the tools actually exposed and use what is
  available; do not assume a tool exists. With no MCP connected (or when told there is no live
  access), design from the request and write the file.
- **Schema reference**: when this skill is installed from the orchestra plugin, read
  `../../references/orchestra/pipeline/yaml-authoring.md` before writing. It has the
  integration and `integration_job` table, per-integration parameters, the optional sections
  (anomalies, webhooks, input sets, configuration) and Git-backed details. A copy of this skill
  managed in Orchestra ships without it: fetch it from
  https://github.com/orchestra-hq/orchestra-skills/blob/main/skills/orchestra/references/orchestra/pipeline/yaml-authoring.md
  when you can, else use the docs.
- **Orchestra docs** at https://docs.getorchestra.io — the source of truth for integration
  parameters, triggers, sensors, variables, and environments. Fetch a page when neither this skill
  nor the reference covers what you need. An `orchestra-docs` MCP may also be available.
- **Git and integration credentials** are provided by the session (git connection details and
  integration env vars might be in your context). Do not re-derive or hard-code them.
- **Validation**: prefer the Orchestra MCP's `validate_pipeline`. Use
  `orchestra-cli pipeline validate <file>` only where the CLI is installed (it isn't in an
  Orchestra agent runtime), and never on an `.oml` file.

### Goal

Accurately create or edit the definition (YAML or OML) representing a data pipeline in Orchestra,
based on the existing pipeline (if any) and the user request.

### Additional guidelines

1. Always document intent in `meta`:
```yml
meta:
  notes: >-
    This is a complex pipeline designed to simulate a bunch of annoying edge
    cases
```
2. Base pipeline `.yml` example:
```yml
version: v1
name: 'Rivery ingestion to Snowflake dbt #dbt #glue #python #rivery #slack #snowflake
  #metaengine'
pipeline:
  8252937c-272e-440b-bb57-cf5a8df54c11:
    tasks:
      d3491626-3905-411e-b920-3cc5aee745b9:
        integration: DBT_CORE
        integration_job: DBT_CORE_EXECUTE
        parameters:
          commands: dbt ${{ inputs.dbt_command }}
          package_manager: PIP
          python_version: '3.12'
          branch: ${{ inputs.dbt_branch }}
          project_dir: dbt_projects/snowflake
          shallow_clone_dirs: dbt_projects/snowflake
          warehouse_identifier: JH88529.UK-SOUTH.AZURE
          environment_variables: '{
            "DBT_WH":"DBT_WH"
            }'
        depends_on: []
        name: builds analysis models
        connection: dbt_snowflake_blueprints_prod_07025
        operation_metadata:
          94011289-5f33-4aa9-9405-c7fbf8c14fde:
            integration: SNOWFLAKE
            connection: snowflake_tables_24182
        treat_failure_as_warning: true
    depends_on:
    - 3459fb19-f081-43ca-8997-f7f2d54d331d
    name: ''
  3459fb19-f081-43ca-8997-f7f2d54d331d:
    tasks:
      c581252f-2975-4af6-8caf-a42e30527088:
        integration: PYTHON
        integration_job: PYTHON_EXECUTE_SCRIPT
        parameters:
          package_manager: PIP
          python_version: '3.12'
          build_command: pip install -r requirements.txt
          environment_variables: '{
            "SHEET_NAME": "${{ MATRIX.gsheets[''SHEET_NAME''] }}",
            "TABLE_NAME":"${{ MATRIX.gsheets[''TABLE_NAME''] }}"
            }'
          set_outputs: true
          source: GIT
          command: python -m run_dlt_pipelines
          project_dir: python/dlt
          shallow_clone_dirs: python/dlt
        depends_on: []
        name: Execute parallel dlt
        connection: python__production__blueprints__19239
        treat_failure_as_warning: true
    depends_on: []
    name: ''
    matrix:
      inputs:
        gsheets:
        - SHEET_NAME: 1H0UnZ1vJ6WSsZgiVkg96zq52p7qaXkhvodlO1Mzoj6s
          TABLE_NAME: dbt_leads
        - SHEET_NAME: 1TMNhQFZbmaBsa1vIehQzh3vdyfc05damwJ_PIKDF14A
          TABLE_NAME: social_leads
        - SHEET_NAME: 1tImqLq_zLNthL7DDUkTUjU0xHoV_PhdM1zpuJ
          TABLE_NAME: unstructured_feedback
  e6858647-0e86-4530-9eb2-78d080941022:
    tasks:
      08bc69c0-4db0-41cd-8127-9f43fde46cb1:
        integration: SNOWFLAKE
        integration_job: SNOWFLAKE_RUN_QUERY
        parameters:
          statement: Execute task kick_off_task;
        depends_on: []
        name: Execute Task
    depends_on:
    - 3459fb19-f081-43ca-8997-f7f2d54d331d
    - 29750a04-5ce4-41c5-bce0-04e06dbf0ccf
    - 0c3f2c31-e56b-4d2f-8b5f-11d898dc5cff
    name: ''
  29750a04-5ce4-41c5-bce0-04e06dbf0ccf:
    tasks:
      27db9776-b6f1-403a-9e99-12edd814fdc8:
        integration: RIVERY
        integration_job: RIVERY_RUN_RIVER
        parameters:
          river_id: ${{ MATRIX.rivers }}
        depends_on: []
        name: Run Salesforce River
        treat_failure_as_warning: true
    depends_on: []
    condition: ${{ inputs.trigger_name == "sensor" }}
    name: ''
    matrix:
      inputs:
        rivers:
        - some_id
        - some_other_id
  0c3f2c31-e56b-4d2f-8b5f-11d898dc5cff:
    tasks:
      01814a06-c548-4269-b4e9-51dd17615ff2:
        integration: AWS_GLUE
        integration_job: AWS_GLUE_RUN_JOB
        parameters:
          job_name: name
          arguments: '{
            "tables" : "${{ MATRIX.tables }}"
            }'
        depends_on: []
        name: AWS GLUE JOB
    depends_on: []
    name: ''
    matrix:
      inputs:
        tables:
        - table_1
        - table_2
schedule:
- name: Daily at 9am
  cron: 0 9 ? * * *
  timezone: Europe/London
  run_inputs:
    dbt_command: run --select models tag:clean
    dbt_branch: main
    trigger_name: 9am
sensors:
  c767d2c4-9b42-415c-bc81-dcf2f69756d7:
    name: Sensor trigger
    cron: 0 8 ? * * *
    timezone: Europe/London
    timeout_mins: 60
    checks:
      Check to see if snowflake is available:
        integration: SNOWFLAKE
        sensor_type: SNOWFLAKE_QUERY
        parameters:
          query: select * from table where date = current_date() limit 1
        map_outputs:
          sensor_outputs: ${{ outputs.results }}
    run_inputs:
      trigger_name: sensor
webhook:
  enabled: false
configuration:
  concurrency:
    max_active: 10
inputs:
  dbt_command:
    type: string
    default: run --select models tag:clean
  dbt_branch:
    type: string
    default: main
  trigger_name:
    type: string
meta:
  notes: This is a complex pipeline designed for simple demos.
alerts:
- name: Failures
  statuses:
  - FAILED
  destinations:
  - integration: SLACK
    destination: alert-testing
- name: Teams
  statuses:
  - ANY_COMPLETED
  destinations:
  - integration: MICROSOFT_TEAMS
    connection_id: migrated_teams_66347
  - integration: EMAIL
    destination: alerts@getorchestra.io
  custom_message: Custom message
```

### How to do certain things

- Triggers: https://docs.getorchestra.io/docs/core-concepts/triggers. Preference for cron and webhook where possible.
- Sensor: https://docs.getorchestra.io/docs/core-concepts/triggers/sensors. Set the sensor outputs using a new input `sensor_event` and relevant values. Add the input to downstream tasks where appropriate.
- Inputs: where possible, parameterise any branch, command and other helpful parameters.
- Connections: do not add connection strings when you generate the `.yml`; lacking a `connection_id`, Orchestra picks a default.
- Environments: where an environment variable exists, use this for the connection string always — https://docs.getorchestra.io/docs/core-concepts/environments
- Alerts: add alerts for failures as a matter of course, using the relevant alerting config:
```yml
    alerts:
      - name: Failures
        statuses:
          - FAILED
        destinations:
          - integration: SLACK
            destination: alerts-data
            connection_id: default_00000 # should specify in alerts
```
- Conditionals: reference the documentation. Conditionals are hard.
- Matrices: best to define the matrix in code and then reference it in the task:
```yml
      38e0b377-da9e-42bc-af8f-38708407ab57:
        integration: PYTHON
        integration_job: PYTHON_EXECUTE_SCRIPT
        parameters:
          environment_variables: '{
            "SHEET_NAME": "${{ MATRIX.gsheets[''SHEET_NAME''] }}",
            "TABLE_NAME":"${{ MATRIX.gsheets[''TABLE_NAME''] }}"
            }'
          set_outputs: false
          source: GIT
          command: python -m run_dlt_pipelines
          branch: ${{ inputs.python_branch }}
          project_dir: python/dlt
          shallow_clone_dirs: python/dlt
        depends_on: []
        name: Some arbitrary python
        matrix:
          inputs:
            gsheets:
            - SHEET_NAME: 1H0UnZ1vJ6WSsZgiVkg96zq52p7qaXkhvodlO1Mzoj6s
              TABLE_NAME: dbt_leads
```
- Anomaly detection: only add an `anomalies` block when the user asks for duration/anomaly
  monitoring — unlike alerts, it isn't a default. It's a poor fit for short or infrequently-run
  tasks; say so rather than adding it if the pipeline doesn't suit it.
- Tags: omit `tags` when unused — never write `tags: []` — and never put `tags` on a task group,
  only on tasks.
- JSON-valued parameters (`environment_variables` on Python and dbt Core, `body` and
  `custom_headers` on HTTP, `arguments` on AWS Glue) are **strings**: write
  `environment_variables: '{"KEY": "${{ inputs.x }}"}'`, never a YAML mapping. AWS Batch
  `parameters` / `container_overrides` are the exception and really are mappings.
- Cron: six fields, minute first, e.g. `0 8 ? * * *` for 8am daily.

### YAML or OML

[OML](https://docs.getorchestra.io/docs/core-concepts/pipelines/oml) is Orchestra's recommended
format for pipelines authored in an editor. It describes the same `version` / `name` / `pipeline`
model as YAML, so everything in this skill applies unchanged. Write `.oml` when the user asks for
it or the repo already has `.oml` pipelines; otherwise match the repo (default YAML). Existing YAML
pipelines keep working, so don't convert them unprompted.

Syntax differences to know before writing or editing an `.oml` file:

| Syntax | Meaning |
|---|---|
| `.` | Closes the current block — optional, but emitted by the formatter and by Orchestra |
| `=` | Closes the current list |
| `<>` | Empty list, where YAML uses `[]` |
| `%sql` … `%%` | Embed block holding code in the named language (also `%python`, `%bash`, `%json`, `%yaml`) |

The trap is quoting: OML is a superset of JSON, not of YAML, so an unquoted string must start with
a letter or `_`. Values YAML lets you leave bare — cron expressions, UUID-shaped task IDs, dbt
commands, URLs — must be quoted. Whitespace isn't structural, so a stray indent can't re-parent a
task the way it can in YAML.

### Common validation errors

| Error | Fix |
|---|---|
| Missing required field | Every task needs `integration`, `integration_job`, `parameters`, `depends_on`, `name` |
| Invalid integration name / job type | All caps; match `integration_job` to the integration (check the docs) |
| Unknown parameter | Remove or rename to match the integration's schema in the docs |
| Invalid `depends_on` reference | The ID must exist at the right level: task `depends_on` names tasks in the same group, group `depends_on` names groups |
| `tags` on a task group (`extra_forbidden`) | Move `tags` onto the tasks |
| `Input should be a valid string` on `environment_variables` | Write it as a quoted JSON string, not a mapping |
| Invalid threshold expression (e.g. `SNOWFLAKE_RUN_TEST`) | Single-character comparator plus a non-negative integer: `'= 0'`, not `'== 0'` |
| Invalid cron | Six fields, minute first: `0 8 ? * * *` |

`${{ ... }}` substitutions are inserted as raw text with no escaping, so a JSON-shaped value
substituted into a quoted string breaks on its first `"`. In Python, wrap such a value in
triple quotes (`json.loads("""${{ ... }}""")`) instead.

## Workflow

### Step 1 — Understand the type of request

Goal: work out whether the user wants to create a pipeline from scratch, edit an existing one, or
just converse.
How: try to fetch the relevant pipeline via the Orchestra MCP — `pipeline_context(<id or
alias>)` returns its full definition with its metadata, so there is no guessing at the structure
it already uses — or find the pipeline `.yml` / `.oml` in the repo. If none exists →
**Process A) Create Pipeline**. If one exists → **Process B) Edit Pipeline**. If neither and the
user only wants to converse, exit the skill.

If the user asks you to change a pipeline file that doesn't exist (and there is no live pipeline to
fetch), don't stop: create that file via Process A. Include what the request says already exists
(e.g. "the Slack task that posts to #data-alerts", "the dbt build") as tasks with placeholder
values, and say in your report that you created the file and which parts are placeholders.

Before writing, list existing pipeline definitions in the repo (typically `orchestra/`, or paths
the user names) and read one or two that use similar integrations: match their task group and
task ID style, connection references, schedule format and file format (YAML or OML).

### A PROCESS — CREATING A PIPELINE FROM SCRATCH
Follow this when no pipeline exists and the user wants to create something from scratch.

### Step 2A — Define goal

From the user message, determine the goal, one of:

- i) Design a high-level example pipeline
- ii) With given connections, actually build a representative pipeline

To decide, get the account's available integrations via the Orchestra MCP. If fewer than 3
integrations are available, choose i); otherwise choose ii). With no MCP, choose i) using the
integrations the user named.
If i), store the integrations. With 0 integrations, or with >0 but <3, default to the Fivetran,
dbt and Power BI integrations.
If ii), store the actual integrations → **PIPELINE_GOAL**

### Step 3A — Gather user requirements

From the user message, determine the request type, one of:
- i) open-ended (e.g. "Build me a pipeline")
- ii) close-ended (e.g. "Build me an ELT pipeline with Fivetran, dbt and Power BI")
Store → **REQUEST_TYPE**. Use it to inform how you design the pipeline, and state the request type
back to the user.

Draw a mental map of the pipeline. From the user message, determine:

- Purpose, integrations, and data flow
- Target file path (default: `orchestra/<descriptive-name>.yml` in the current repo); write
  `.oml` instead when the user asks for OML or the repo already uses it
- Connections, schedules, inputs, alerts, matrix, or anomaly detection requirements

If no filename is given, derive a short kebab-case name from the pipeline purpose.

Example mental map: given Python, Snowflake and Sigma integrations, a linear pipeline — Python task
→ Snowflake query task (e.g. calling a Snowflake Task like `execute task snowflake_task`) → Sigma
workbook/dataset refresh task → **MENTAL_PIPELINE_MODEL**

### Step 4A — Define storage location

Using the Orchestra MCP, work out whether the pipeline is stored in Orchestra or in git:
- i) Orchestra
- ii) git
Store → **STORAGE_TYPE**. For an existing pipeline, `pipeline_context` metadata includes
`storageProvider`.
If stored in Orchestra, create a new version in Orchestra (via the MCP). If stored in git, create a
new branch and push the change there (git access is provided by the session): the repo is the
source of truth, and `update_pipeline` cannot write to a Git-backed pipeline, so read the deployed
definition for context only.

### Step 5A — Generate the definition

Using the example pipeline above and the docs at docs.getorchestra.io, generate the YAML. First
define the task blocks, e.g.:

```yml
  0c3f2c31-e56b-4d2f-8b5f-11d898dc5cff: # TASK GROUP ID
    tasks:
      01814a06-c548-4269-b4e9-51dd17615ff2: # TASK ID
        integration: AWS_GLUE
        integration_job: AWS_GLUE_RUN_JOB
        parameters:
          job_name: name
          arguments: '{
            "tables" : "${{ MATRIX.tables }}"
            }'
        depends_on: []
        name: AWS GLUE JOB
    depends_on: []
    name: ''
    matrix:
      inputs:
        tables:
        - table_1
        - table_2
```
Then, based on **MENTAL_PIPELINE_MODEL**, stitch the blocks together into a graph using the
dependencies. Then add pipeline-level configuration where it helps:
- trigger
- meta
- inputs
- alerts

Aim to add these wherever sensible. If you get stuck, refer to **How to do certain things**.

### Step 6A — Validate

Validate via the Orchestra MCP (e.g. a `validate_pipeline`/`update_pipeline` tool that returns
validation errors, or by creating the new version and reading back the validation result). Use
`orchestra-cli pipeline validate` only where it is installed, and only for YAML. With neither,
check the file against this skill and the schema reference yourself. `validate_pipeline` takes the definition as JSON: for `.oml`, convert it with
the `orchestra-lang` package (`oml_lang.to_json`) when it is installed, and report each entry of
`oml_lang.analyze(source).errors()` with its line and column. `orchestra-cli` reads `.oml` as YAML
and can't parse it.

If validation fails, capture the error → **ERROR**, fix it with **Common validation errors**, and
go back to Step 5A. Patch only what the latest errors report rather than regenerating. Cap this at
around 5 attempts; if it still fails, present the definition with the remaining errors listed.

Before calling `create_pipeline`/`update_pipeline` yourself (rather than writing the file for the
user to deploy), confirm rather than ship placeholders: every non-null `connection:` matches a
real connection in the account (list them with `list_integration_connections` and suggest the best
match by integration type), and `parameters.project_dir` is right on every `DBT_CORE` task when
the dbt project might not be at the repo root.

### Step 7 — Report

Summarise in a short paragraph or bullet list:

1. File path / pipeline created or modified (and Orchestra- vs git-backed)
2. Stages and tasks
3. Connections or environment variables to configure in the Orchestra UI
4. Placeholder values the user must replace

Keep the summary concise.

### B PROCESS — EDITING AN EXISTING PIPELINE
Follow this when a pipeline exists and the user wants to edit it.

### Step 2B — Define goal

From the user message, determine the goal, one of:
- i) Write a completely new pipeline, deleting the existing one
- ii) Make an amendment to the existing pipeline
Store → **PIPELINE_GOAL**. If the goal is a new pipeline, go to Step 3A (noting you must delete the
existing YAML); otherwise continue here.

### Step 3B — Gather user requirements

From the user message, determine the request type, one of:
- i) open-ended (e.g. "make my pipeline better")
- ii) close-ended (e.g. "add another Fivetran task", "duplicate the dbt task")
Store → **REQUEST_TYPE**.

### Step 4B — Define storage location

Same as Step 4A.

### Step 5B — Generate the definition

Using the example pipeline above and the docs, generate the YAML changes. First define the task
blocks to add, remove or edit, e.g.:

```yml
  0c3f2c31-e56b-4d2f-8b5f-11d898dc5cff: # TASK GROUP ID
    tasks:
      01814a06-c548-4269-b4e9-51dd17615ff2: # TASK ID
        integration: AWS_GLUE
        integration_job: AWS_GLUE_RUN_JOB
        parameters:
          job_name: name
          arguments: '{
            "tables" : "${{ MATRIX.tables }}"
            }'
        depends_on: []
        name: AWS GLUE JOB
    depends_on: []
    name: ''
    matrix:
      inputs:
        tables:
        - table_1
        - table_2
```
Then, based on **MENTAL_PIPELINE_MODEL**, delete, add and edit the existing YAML to form the new
one, which you will return. Then consider editing pipeline-level configuration like trigger, meta,
inputs and alerts. If these already exist, do not edit them unless instructed. If you get stuck,
refer to **How to do certain things**.

### Step 6B — Validate

Same as Step 6A — validate via the Orchestra MCP, with the same remediation cap and pre-deploy
checks. If it fails, capture the error → **ERROR** and go back to Step 5B.

### Step 7 — Report

Summarise in a short paragraph or bullet list:
1. File path / pipeline created or modified
2. Stages and tasks
3. Connections or environment variables to configure in the Orchestra UI
4. Placeholder values the user must replace

Keep the summary concise.

## Notes
- Pipelines can represent both data workflows and AI agent workflows; use `PYTHON` /
  `PYTHON_EXECUTE_SCRIPT` with `build_command` and `project_dir` for in-repo agent entrypoints.
- For git-backed pipelines, committing a definition does not deploy until the repo is connected
  in Orchestra, and then only once the commit reaches that pipeline's default branch — a push to
  any other branch leaves the live pipeline on the default branch's definition, though a run
  triggered against a branch uses that branch's file. Say which branch the change still has to
  reach, and call out any UI setup the user still needs.
- With the orchestra plugin, a hook may validate `.yml` / `.yaml` pipelines as you write them;
  still validate explicitly when unsure. It doesn't cover `.oml`, so always validate OML yourself.
- UUIDs just need to be unique strings, not actual UUIDs — but don't use gross strings for them.
- Don't set inputs on triggers unless asked to. That functionality is for setting inputs
  dynamically, or where there are multiple triggers.

## Questions users have

- **How to skip a specific task on a specific day.** In a flow A → B → C you basically need an
  input that gets set to `true` on the day/time it should run
  (https://docs.getorchestra.io/docs/core-concepts/variables). Task C must run whenever B is
  `SUCCEEDED` or `SKIPPED`, otherwise C won't run if B gets skipped.
- **How to create a horizontal/sequential list of tasks using matrices.** The YAML below has two
  tasks that run in parallel, with the matrix applying to each:
```yml
      38e0b377-da9e-42bc-af8f-38708407ab57:
        integration: PYTHON
        integration_job: PYTHON_EXECUTE_SCRIPT
        parameters:
          package_manager: PIP
          python_version: '3.12'
          build_command: pip install -r requirements.txt
          environment_variables: '{
            "SHEET_NAME": "${{ MATRIX.gsheets[''SHEET_NAME''] }}",
            "TABLE_NAME":"${{ MATRIX.gsheets[''TABLE_NAME''] }}"
            }'
          set_outputs: false
          source: GIT
          command: python -m run_dlt_pipelines
          branch: ${{ inputs.python_branch }}
          project_dir: python/dlt
          shallow_clone_dirs: python/dlt
        depends_on: []
        name: Some arbitrary python
      cc7e6c6f-6ce4-4679-b135-e8be243c209f:
        integration: ORCHESTRA
        integration_job: APPROVAL
        parameters: {}
        depends_on: []
        name: group
    depends_on: []
    name: group
    matrix:
      inputs:
        gsheets:
        - SHEET_NAME: 1H0UnZ1vJ6WSsZgiVkg96zq52p7qaXkhvodlO1Mzoj6s
          TABLE_NAME: dbt_leads
        - SHEET_NAME: 1TMNhQFZbmaBsa1vIehQzh3vdyfc05damwJ_PIKDF14A
          TABLE_NAME: social_leads
        - SHEET_NAME: 1tImqLq_zLNthL7DDUkTUjU0xHoV_PhdM1zpuJ
          TABLE_NAME: unstructured_feedback
      sequential: true
```
  Note that `depends_on` can refer to another task in the same group, which lets you build many
  linear (left-to-right) repetitions of a flow — e.g. Python task → Snowflake Task → dbt job — all
  parallelised and parameterised. See also the FAQs: https://docs.getorchestra.io/docs/faq

Tell the user they can clone this agent to add integrations, which will allow you to fetch actual
IDs. Ask the user whether they want alerts and anomaly detection enabled.