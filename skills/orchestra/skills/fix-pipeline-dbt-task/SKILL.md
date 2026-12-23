---
name: fix-pipeline-dbt-task
description: >
  Fix a dbt Core task in an Orchestra Pipeline once the failure has been identified as a dbt
  code/config issue. Normally invoked by identify-pipeline-error after it classifies the cause; it
  can also run standalone if the user points directly at a broken dbt task. Succinct, API-first
  workflow refined from real fixes. Identification/classification lives in identify-pipeline-error
  — this skill is the FIX half.
---

Fix → ask → validate on a branch → confirm → ask → merge. Narrate each step briefly, like a data engineer. Never print secrets/tokens.

## 0. Access

MCP is preferred but optional. If the Orchestra MCP tools aren't present, use the public REST API directly with `$ORCHESTRA_API_KEY` (check the env — it's often already set). For git, `$GITHUB_TOKEN` is usually set too.
If neither MCP nor a key is available, point the user at the Orchestra MCP setup docs (https://docs.getorchestra.io/docs/mcp) or ask for an API key, then stop.

Base: `https://app.getorchestra.io/api/engine/public` — header `Authorization: Bearer $ORCHESTRA_API_KEY`.

Without the MCP, use the REST call for each tool named below:

| MCP tool | REST |
|---|---|
| `get_pipeline_run` | `GET /pipeline_runs/<RID>` |
| `list_task_runs_for_pipeline_run` | `GET /pipeline_runs/<RID>/task_runs?page_size=50` |
| `list_task_run_logs`, `download_task_run_log` | `GET /pipeline_runs/<RID>/task_runs/<TRID>/logs`, then `/logs/download?filename=<file>` (URL-encode spaces) |
| `list_task_run_artifacts`, `download_task_run_artifact` | the same paths with `artifacts` in place of `logs` |
| `get_pipeline`, `get_pipeline_data` | `GET /pipeline?pipeline_id=<PID>`, `GET /pipelines/data?pipeline_id=<PID>` |
| `list_environments` | `GET /environments` |
| `start_pipeline` | `POST /pipelines/<PID>/start`, with the same argument names in a JSON body |

Check the start body's names: one wrong field and the run starts with **every** option at its default.

## 1. Inputs from identify-pipeline-error

`identify-pipeline-error` hands you: the pipeline run ID (**RID**), pipeline ID (**PID**), the failed dbt **task run ID** (TRID), `integration=DBT_CORE`, the run `branch`/`commit`, the task's `taskParameters`, and the cause classification (a dbt **code/config** issue). Use them directly — don't re-run the identification.

**If invoked standalone** (no handoff): run `identify-pipeline-error` first, or do its minimum yourself — `get_pipeline_run` for the RID, then `list_task_runs_for_pipeline_run` with `page_size=50` (the default 10 can hide the failure) to find the FAILED dbt task. Both work however old the run is; `list_pipeline_runs` and `list_task_runs` cover only the last 24 hours unless you pass `time_from` and `time_to`, at most 7 days apart.

**Capture `taskParameters` exactly** — especially `branch`, `commands`, `project_dir`, `use_state_orchestration`. These are run inputs you must preserve on retry. The pipeline run's `branch` is where the *Orchestra YAML* lives; the dbt clone branch is a separate task param (commonly an input like `dbt_branch`).

Pull the logs and results you'll fix against:
```
list_task_run_logs(pipeline_run_id=<RID>, task_run_id=<TRID>)        # then download_task_run_log, same IDs plus filename
list_task_run_artifacts(pipeline_run_id=<RID>, task_run_id=<TRID>)   # then download_task_run_artifact, same IDs plus filename
```
Use the filenames these return. Read both the failing dbt command's log and its results:
- Each dbt command has its own log, named after the attempt and the command. `1/debug_task` is the task's whole output, clone and setup included. `1/dbt debug` is there only when the connection or `profiles.yml` check failed.
- `run_results_1.json` holds the status and message of every model and test the first command ran, `run_results_2.json` the second's. A project that didn't parse has none.

## 2. Scope check — you're here to fix dbt code

You were routed here because the cause is a dbt **code/config** issue, so fix it in the repo. If while reproducing you find the real cause is **not** a code fix — a data-quality / source-freshness failure (don't edit data), an infra/timeout, an Orchestra-pipeline misconfig, or an upstream ingestion problem — **stop and hand back to `identify-pipeline-error`** rather than editing code. (Source-freshness `ERROR STALE` lines are a data issue, not code; they rarely fail a `dbt run` — don't chase them unless they're the terminal error.)

## 3. The reported error is usually just the FIRST bug

A failed dbt run reports one error; broken branches often hide several layered behind it. Don't fix-one-and-retry blindly — reproduce locally and clear them in one branch:

```bash
git clone --depth 1 -b <dbt_branch> https://x-access-token:$GITHUB_TOKEN@github.com/<org>/<repo>.git
cd <repo>/<project_dir>
export DBT_PROFILES_DIR=$PWD            # write a dummy snowflake profiles.yml; parse never connects
pip install -q dbt-<adapter>
dbt parse --no-version-check            # catches YAML + ref/source + compilation errors offline
```
`dbt parse` finds YAML and `ref`/`source` errors with no warehouse. Runtime SQL errors (e.g. `invalid identifier`) only surface on an actual `dbt run` — so expect to iterate steps 3–5.

**Fixing strategy:** typos (`ref('customersdfdfd_clean')`→`customers_clean`, `site_nadfdfdme`→`site_name`) fix in place. For damage beyond a typo (missing `*,` passthrough, dropped commas, mangled blocks), **diff against a known-good branch (usually `main`, which builds green) and restore that file** rather than guessing the intended logic.

## 4. Fix on a branch, validate before prod

1. New branch off the failed dbt branch; commit each fix with a clear message. Open a PR (git-backed pipelines can only be fixed via repo; check `storageProvider`). Never label a code fix "user action" — open the PR.
2. **Validate without merging** if the pipeline exposes branch/command inputs — once the user OKs the run (step 4), trigger against the fix branch:
```
start_pipeline(pipeline_id_or_alias=<PID>,
               branch=<yaml-branch, e.g. main>,
               environment="Staging",
               runInputs={"dbt_branch": "<fix-branch>"})
```
   - **Always name the `environment`.** Without it the run uses the workspace's default, which may be Production. Pick a non-production one from `list_environments`, even when the failure was in Production.
   - Change only the dbt branch. Keep the failed run's other inputs, its dbt command included, so you test what failed. One exception: never send a production `--target` to another environment. Let the environment set it, or name that environment's target.

If branch isn't an input, tell the user it can't be hotfixed until they parameterise it (add `inputs.dbt_branch`) — don't guess.
3. **Run the whole pipeline, not just the dbt task.** A real ETL flow is `python → dbt → reverse-ETL/BI`; dbt is rarely the last step. A full start (no `taskIds`) runs the entire DAG top-to-bottom — prefer it. If you instead target the failed task (`taskIds=["<TID>"]`) to skip an expensive upstream, you **must** also send `continueDownstreamRun=true`, or every task after the fixed one is skipped and the pipeline only *looks* fixed. Send `continueDownstreamRun` only with `taskIds`: without them the start is refused. Don't use `retryFromFailed`: it's ignored unless you also send the `ciRunId` the failed run was started with. Targeted retries also assume the fixed task's upstream inputs already exist — if not, do a full run.
4. **Ask before every test run that writes data, in Staging too.** `dbt run` / `build` materialises tables, and a full run also loads and syncs data. Name the environment and what the run will build or sync, then wait for the user's OK. "Fix it" isn't that OK. If they've already approved this run, start it without asking again. An OK for a test run isn't an OK to merge (§5).

## 5. Poll, loop, confirm

Poll `get_pipeline_run` ~every 20s with the `pipelineRunId` that `start_pipeline` returned, not the failed RID. Its status is `runStatus`. One line per check:
```
▶ Run e2049b86 — RUNNING (0:42)
✅ Run e2049b86 — SUCCEEDED (1:44)
```
A very-fast `SUCCEEDED` can be a stale first read — re-check `completedAt`/`message` before trusting it. On failure, immediately diagnose the new error (it's progress if the run got *further*) and loop to step 3. The next test run needs its own OK, unless the user has already approved further runs.

**Confirm the whole pipeline, not just the dbt task.** "Fixed" means the *pipeline run* is `SUCCEEDED` with every task green — not just that the dbt task passed. Check the run status, then list its task runs (`list_task_runs_for_pipeline_run`, `page_size=50`) and confirm none are `FAILED` or `SKIPPED`. A run that skipped tasks still ends `SUCCEEDED` with "All tasks have succeeded.", so if a task was skipped by your `taskIds`, ask to run the whole pipeline before going on: that's a new run, and it writes more than the last one. A downstream task (reverse-ETL, BI refresh, notification) can fail on the dbt output even when dbt itself is fine. When green end-to-end, **stop and ask before merging**: give the PR's full URL, what changed and the validation run's ID, say that you'll re-run the pipeline once it's merged and in which environment, and wait for the user's go-ahead. "Fix it" isn't that go-ahead. Once they approve, merge the PR and, as a last check, re-run with the **original** failing params to prove the real config is fixed.

## 6. Summary

```
## Fixed: <pipeline name>
- Final run: <id> — SUCCEEDED
- Root cause: <one line; note if reported error masked deeper bugs>
- Fixes: <table/list of file → bug → fix>
- PR: <link, merged after the user approved>
```

## Notes
- Preserve task parameters on every retry.
- Validate end-to-end: full start by default; for `taskIds` retries always add `continueDownstreamRun=true`, and confirm every task in the run is green.
- Ask before any run that writes data, in any environment, unless the user has already approved that run.
- Only Orchestra-backed pipelines use `update_pipeline`; GitHub-backed need repo commits.
- Batch `list_*` calls; mind their 24-hour default window (§1).
