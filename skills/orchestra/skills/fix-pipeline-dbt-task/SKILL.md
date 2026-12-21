---
name: fix-pipeline-dbt-task
description: >
  Fix a dbt Core task in an Orchestra Pipeline once the failure has been identified as a dbt
  code/config issue. Normally invoked by identify-pipeline-error after it classifies the cause;
  it can also run standalone if the user points directly at a broken dbt task. Succinct,
  MCP-first workflow refined from real fixes. Identification/classification lives in
  identify-pipeline-error — this skill is the FIX half: reproduce → fix → validate on a branch →
  confirm → merge.
---

Fix → validate on a branch → confirm → merge. Narrate each step briefly, like a data engineer. Never print secrets/tokens.

## 0. Access

Use the connected Orchestra MCP. For git, `$GITHUB_TOKEN` is usually set.

## 1. Inputs from identify-pipeline-error

`identify-pipeline-error` hands you: the pipeline run ID (**RID**), pipeline ID (**PID**), the failed dbt **task run ID** (TRID), `integration=DBT_CORE`, the run `branch`/`commit`, the task's `taskParameters`, and the cause classification (a dbt **code/config** issue). Use them directly — don't re-run the identification.

**If invoked standalone** (no handoff): run `identify-pipeline-error` first, or do its minimum yourself — `list_task_runs_for_pipeline_run` on the RID (or `whats_broken`) to find the FAILED dbt task, then `diagnose(<TRID>)` for its parameters and log tail.

**Capture `taskParameters` exactly** — especially `branch`, `commands`, `project_dir`, `use_state_orchestration`. These are run inputs you must preserve on retry. The pipeline run's `branch` is where the *Orchestra YAML* lives; the dbt clone branch is a separate task param (commonly an input like `dbt_branch`).

Pull the logs you'll fix against:
```
list_task_run_logs(pipeline_run_id=<RID>, task_run_id=<TRID>)                           # list filenames
download_task_run_log(pipeline_run_id=<RID>, task_run_id=<TRID>, filename="1/debug_task")  # or e.g. "1/dbt run"
```
`debug_task` = `dbt debug` (config/YAML validation); `dbt run` / `dbt build` = compile + execution.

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
2. **Validate without merging** if the pipeline exposes branch/command inputs — trigger against the fix branch:
```
start_pipeline(alias_or_pipeline_id=<PID>,
               branch="<yaml-branch, e.g. main>",
               run_inputs={"dbt_branch": "<fix-branch>", "dbt_command": "run"})
```
If branch isn't an input, tell the user it can't be hotfixed until they parameterise it (add `inputs.dbt_branch`) — don't guess.
3. **Run the whole pipeline, not just the dbt task.** A real ETL flow is `python → dbt → reverse-ETL/BI`; dbt is rarely the last step. A full `start_pipeline` runs the entire DAG top-to-bottom — prefer it. A retry of only the failed task skips every task after it unless downstream tasks are continued too, so the pipeline only *looks* fixed; it also assumes the fixed task's upstream inputs already exist. When in doubt, do a full run.
4. `dbt run` / `build` materialises tables. If the env is **Production**, get the user's OK first **unless** they've said to proceed. Then it's their call.

## 5. Poll, loop, confirm

Poll `get_pipeline_run(<RID>)` ~every 20s, one line per check:
```
▶ Run e2049b86 — RUNNING (0:42)
✅ Run e2049b86 — SUCCEEDED (1:44)
```
A very-fast `SUCCEEDED` can be a stale first read — re-check `completedAt`/`message` before trusting it. On failure, immediately diagnose the new error (it's progress if the run got *further*) and loop to step 3.

**Confirm the whole pipeline, not just the dbt task.** "Fixed" means the *pipeline run* is `SUCCEEDED` with every task green — not just that the dbt task passed. Check the run status, then list its task runs (`list_task_runs_for_pipeline_run` with `include_superseded=false`) and confirm none are `FAILED`. A downstream task (reverse-ETL, BI refresh, notification) can fail on the dbt output even when dbt itself is fine. When green end-to-end, merge the PR. As a last check, re-run with the **original** failing params to prove the real config is fixed.

## 6. Summary

```
## Fixed: <pipeline name>
- Final run: <id> — SUCCEEDED
- Root cause: <one line; note if reported error masked deeper bugs>
- Fixes: <table/list of file → bug → fix>
- PR: <link, merged>
```

## Notes
- Preserve task parameters on every retry.
- Validate end-to-end: full `start_pipeline` by default, and confirm every task in the run is green.
- Confirm before retrying data-writing pipelines in Production unless told to proceed.
- Only Orchestra-backed pipelines use `update_pipeline`; GitHub-backed need repo commits.
- Batch `list_*` calls; mind the 7-day metadata window.
