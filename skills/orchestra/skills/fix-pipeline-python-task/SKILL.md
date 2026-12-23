---
name: fix-pipeline-python-task
description: >
  Fix a Python task in an Orchestra Pipeline once the failure has been identified as a Python code
  / dependency / destination-schema issue. Normally invoked by identify-pipeline-error after it
  classifies the cause; it can also run standalone if the user points directly at a broken Python
  task. Succinct, API-first. Biased toward editing the script and re-running until it works, with
  additive-only schema changes to the destination. Identification/classification lives in
  identify-pipeline-error — this skill is the FIX half.
---

Locate the script → check what it lands → fix → validate → confirm → ask → merge/save. Narrate each step briefly, like a data engineer. Never print secrets/tokens.

## 0. Access

MCP is preferred but optional. If the Orchestra MCP tools aren't present, use the public REST API with `$ORCHESTRA_API_KEY` (check the env — often already set). For git, `$GITHUB_TOKEN` is usually set. For schema checks you also need a **warehouse credential** (Snowflake/BigQuery) or **S3/object-store credential** — ask the user if not present.
If neither MCP nor an Orchestra key is available, point the user at the Orchestra MCP setup docs (https://docs.getorchestra.io/docs/mcp) or ask for an API key, then stop.

Base: `https://app.getorchestra.io/api/engine/public` — header `Authorization: Bearer $ORCHESTRA_API_KEY`.

Without the MCP, use the REST call for each tool named below:

| MCP tool | REST |
|---|---|
| `get_pipeline_run` | `GET /pipeline_runs/<RID>` |
| `list_task_runs_for_pipeline_run` | `GET /pipeline_runs/<RID>/task_runs?page_size=50` |
| `list_task_run_logs`, `download_task_run_log` | `GET /pipeline_runs/<RID>/task_runs/<TRID>/logs`, then `/logs/download?filename=<file>` (URL-encode spaces) |
| `diagnose` | no single call: read the task run and its logs |
| `get_pipeline`, `get_pipeline_data` | `GET /pipeline?pipeline_id=<PID>`, `GET /pipelines/data?pipeline_id=<PID>` |
| `update_pipeline` | `PUT /pipelines` |
| `start_pipeline` | `POST /pipelines/<PID>/start`, with the same argument names in a JSON body |

Check the start body's names: one wrong field and the run starts with **every** option at its default.

## 1. Inputs from identify-pipeline-error

`identify-pipeline-error` hands you: the pipeline run ID (**RID**), pipeline ID (**PID**), the failed Python **task run ID** (TRID), `integration=PYTHON`, the run `branch`/`commit`, the task's `taskParameters`, and the cause classification (a Python **code / dependency / destination-schema** issue). Use them directly — don't re-run the identification.

**If invoked standalone** (no handoff): run `identify-pipeline-error` first, or do its minimum yourself — `get_pipeline_run` for the run, then `list_task_runs_for_pipeline_run` with `page_size=50` to find the FAILED Python task. Both work however old the run is. `list_pipeline_runs` and `list_task_runs` cover only the last 24 hours unless you pass `time_from` and `time_to`, at most 7 days apart.

**Capture `taskParameters` exactly** — `source` (`GIT` or `INLINE`), `command` or `code`, `build_command`, `python_version`, `package_manager`, `branch`, `project_dir`, `environment_variables` — plus the run's `envName` and the values its pipeline inputs had. Preserve them on every retry. The pipeline run's `branch` is where the *Orchestra YAML* lives; the script's source branch (if git-backed) is a separate task param.

Pull the logs you'll fix against:
```
diagnose(task_run_id=<TRID>)                                   # messages, parameters, log tail
list_task_run_logs(pipeline_run_id=<RID>, task_run_id=<TRID>)  # then download_task_run_log for a full log
```
Read the Python traceback bottom-up: the last exception line is the real error, not the first. But after `The above exception was the direct cause of the following exception`, the last error is only a wrapper: the cause is above that line.

If the script hasn't changed since the last good run, compare the two logs' installed versions. An unpinned package that moved is a dependency fault: pin it to the version that worked rather than rewriting the script for the new one.

## 2. Scope check — you're here to fix the script

You were routed here because the cause is a Python **code / dependency / destination-schema** issue — fix the script (and, additively, the destination shape, §4). If while reproducing you find the real cause is **not** that — an infra/timeout/memory problem (exit code 137 or `Killed` means out of memory), or a pure upstream failure (source API down, empty extract) you can't fix from here — **stop and hand back to `identify-pipeline-error`** rather than editing the script, even if a change to it could avoid the problem: suggest that change in the hand-back, and don't start on it. Data/schema mismatches (the script writes a shape the destination rejects) **are** in scope: handle them additively in §3–4.

## 3. Locate the script — it may NOT be in git

Python tasks come in two shapes; `source` in `taskParameters` says which:
- **Git-backed** (`source: GIT`, the default: `command`, with optional `branch` and `project_dir`): the repo is the one on the task's connection. Clone it and reproduce locally.
  ```bash
  git clone --depth 1 -b <branch> https://x-access-token:$GITHUB_TOKEN@github.com/<org>/<repo>.git
  cd <repo>/<project_dir> && <build_command>
  <command>                  # reproduce; iterate edit → run
  ```
- **Inline** (`source: INLINE`): the script is the task's `code` parameter in the pipeline definition (`get_pipeline_data`). `storageProvider` from `get_pipeline` says where that definition lives:
  - `ORCHESTRA`: there's no repo to PR. You'll fix `code` with `update_pipeline` (§5). State clearly to the user that this script isn't version-controlled and recommend they back it into git so it can be PR'd and CI-tested.
  - Anything else (e.g. `GITHUB`): the script is in the pipeline's YAML in that repo. Fix it there with a PR.

If the script writes data, a local run writes it too: leave the write out, or ask first as in §5.

Either way: **heavy bias toward making it actually run.** Edit → execute → read the next error → repeat, exactly like fixing layered dbt bugs. Don't declare it unfixable after one error; the first traceback usually masks the next.

## 4. Check what lands — verify the destination schema

Python tasks almost always drop data into a warehouse or S3. Before and after a fix, confirm the *actual landed shape* rather than trusting the script's intent.

- **Warehouse** (with a credential):
  ```sql
  SELECT column_name, data_type FROM <db>.INFORMATION_SCHEMA.COLUMNS
  WHERE table_schema='<SCHEMA>' AND table_name='<TABLE>';     -- or DESCRIBE TABLE
  SELECT COUNT(*) FROM <db>.<schema>.<table>;                  -- did rows actually land?
  ```
- **S3 / object store**: list the target prefix, read one object's header/schema (parquet metadata or CSV header), confirm partition path and that new files appeared with the run timestamp.

Compare the columns/types the script writes against what's there. A schema-mismatch failure is the signal to evolve the destination — additively.

### Additive-only rule (important)
Bias **strongly** toward upward-compatible schema changes; never destroy data or shape:
- ✅ `ALTER TABLE ... ADD COLUMN` for a new field; widen a type (e.g. `INT`→`NUMBER`, `VARCHAR(50)`→`VARCHAR(200)`); add a new partition/prefix.
- ✅ Make the script tolerant: select/write columns explicitly, default missing values, append rather than overwrite.
- ❌ No `DROP`/`DELETE`/`TRUNCATE`, no renaming/removing columns, no narrowing types, no recreating the table to "fix" it.
- Run the DDL on the staging copy of the table first, once the user has approved it with the test run (§5). **Production's needs its own OK**, with the exact statement: ask for it along with the merge (§6).
- If a fix genuinely requires a destructive change, **stop and ask** — present it as the last option with the exact DDL, don't apply it.

## 5. Fix, then validate before trusting prod

1. **In a repo:** new branch off the script's branch, commit each fix clearly, open a PR. **Inline, Orchestra-backed:** save a draft with `update_pipeline`: the whole definition from `get_pipeline_data` with only `code` changed, and `published: false`. The schedule keeps running the published version. Note the `latestVersionNumber` it returns, and tell the user the script isn't version-controlled.
2. Once the user has approved it (step 4), or if they already have, start a validation run of the fix:
   ```
   start_pipeline(
     pipeline_id_or_alias = <PID>,
     environment   = <staging environment>,    # always name it: left out, it runs in the default one, often Production
     branch        = <yaml-branch>,            # Git-backed pipelines: the YAML's branch, not the script's
     versionNumber = <draft's version>,        # Orchestra-backed drafts: left out, it runs the published version
     runInputs     = { ...original inputs, with the script's branch input set to the fix branch... }
   )
   ```
   Use these names exactly: over the API, one wrong field and the run starts with **every** option at its default. If the script's `branch` isn't an input, set it to the fix branch in a draft (Orchestra-backed) or on a branch of the YAML (Git-backed), never in what Production runs.
3. **Run the whole pipeline, not just the Python task.** Python is usually the *first* step of `python → dbt → reverse-ETL/BI` — the data it lands is what every downstream task consumes. A start with neither `taskIds` nor `continueDownstreamRun` runs the entire DAG top-to-bottom — prefer it, because it proves dbt and downstream actually accept the new output. If you target just the failed task (`taskIds: ["<TID>"]`), you **must** also send `continueDownstreamRun: true`, or the load succeeds in isolation while dbt/BI are skipped — and a schema change you just made (§4) goes unverified downstream. Never send `continueDownstreamRun` without `taskIds`: the API rejects it. `retryFromFailed` does nothing unless the failed run was started with a `ciRunId`.
4. **Ask before every test run that writes data, in any environment, Staging included.** Python tasks mutate the warehouse/S3, so that's nearly all of them. "Fix it" isn't an OK. Pick a dev/staging environment or a scratch schema, and Production only if there's nowhere else. Send this, and wait:
   ```
   ## Ready to test: <pipeline name>
   - Fix: <the PR's full URL, or the draft's version number> — <what changed>
   - Test run: <the whole pipeline, or which tasks> in <environment>
   - It will write: <tables, files and downstream syncs; added to or replaced>
   - First: <exact staging DDL, or "nothing">

   Reply `run` to start it.
   ```
   **Already approved in the conversation?** Then skip this message: start the run and say it's started. Raise anything they should know, but don't ask for `run` again. Their OK covers that run only. Ask again before another one, unless they said you can repeat it, and never take it as an OK to merge or publish (§6).
5. **Watch for non-idempotent appends** (re-running may duplicate rows): check the failed run's log for rows it committed before it failed, tell the user which ones, and settle how to clear them before anything reruns there. Deleting them needs their OK.

## 6. Poll, loop, confirm

Poll `get_pipeline_run` ~every 20s with the `pipelineRunId` the start returned, not the failed run's ID, and read `runStatus`, one line per check:
```
▶ Run e2049b86 — RUNNING (0:42)
✅ Run e2049b86 — SUCCEEDED (1:44)
```
A very-fast `SUCCEEDED` can be a stale first read — re-check `completedAt`/`message`. On failure, diagnose the new error (getting *further* is progress) and loop to §3. The next test run needs its own OK (§5).

**Confirm the whole pipeline, not just the Python task.** "Fixed" means the *pipeline run* is `SUCCEEDED` with every task green — list its task runs (`list_task_runs_for_pipeline_run`, `page_size=50`) and confirm none are `FAILED`, and none `SKIPPED` that should have run. The most common trap: the Python load goes green but the downstream **dbt** task fails because it didn't expect the new/changed column — that's exactly why you run downstream (and why schema changes must be additive, §4). Then **also verify the data landed** (§4: row count > 0, expected columns present) — a Python task can exit 0 yet write nothing. If nothing landed or a task was skipped, the fix isn't proven: find out why before you ask for a merge.

When green end-to-end, **stop and ask before merging or publishing**. "Fix it" isn't that go-ahead, and neither is an OK to a test run. Send this, and wait:
```
## Ready for review: <pipeline name>
- What broke: <task and error>, because <root cause>
- Fix: <the PR's full URL, https://…, not just its number; or the draft's version number> — <what changed>
- Branch run: <run ID> in <environment> — SUCCEEDED, <N rows landed>
- Production still needs: <exact DDL, rows to clear, or "nothing">
- After your OK: <merge or publish>, then re-run in <original environment>, which writes <tables>

Reply `merge` (or `publish`) to go ahead, or `reject` to drop it.
```
Once they approve: apply the DDL they approved, merge the PR (or `update_pipeline` with the same definition and `published: true`), and re-run in the original environment with the original params to prove the real config works.

## 7. Summary

```
## Fixed: <pipeline name>
- Final run: <id> — SUCCEEDED
- Root cause: <one line>
- Fixes: <script change(s); any additive schema change with the DDL>
- Data check: <table/prefix — N rows, columns confirmed>
- PR / definition: <link or "inline, not version-controlled — recommend backing to git">
```

## Notes
- Preserve task parameters on every retry.
- Validate end-to-end: a full start by default; with `taskIds` always add `continueDownstreamRun: true`, and confirm every task in the run is green — a Python fix isn't done until the downstream dbt/BI tasks accept its output.
- Additive schema changes only; never drop/delete/narrow without explicit approval.
- Ask before every test run that writes data, in any environment; mind append-duplication.
- Inline scripts in an Orchestra-backed pipeline can't be PR'd or CI-tested — always recommend version-controlling them.
- Only Orchestra-backed pipelines use `update_pipeline`; Git-backed need repo commits.
