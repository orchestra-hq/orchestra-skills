---
name: incident-fundamentals
description: The incident model, how incidents are named and grouped at ingest, why they carry no error text, how to read the timeline and write to it as Orchestra AI, and using lineage/asset state/ownership when diagnosing or grouping.
---

# Incident fundamentals

An incident is a group of failure or anomaly events — and warning events, for
an account that has opted in — that can be owned, triaged and resolved. It has:

- **status** — `OPEN`, `INVESTIGATING`, `RESOLVED`, `DISMISSED`
- **severity** — `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, set from what opened it:
  `FAILED` opens at `HIGH`, `WARNING` at `MEDIUM`, `ANOMALY` at `LOW`; a
  claiming monitor's own severity overrides that. An external event (one a
  customer's own system sent in) only ever lands through a monitor, at its
  severity or `MEDIUM` when it sets none. A later
  event can raise it and never lowers it. No event sets `CRITICAL` on its
  own; only a person, or a monitor configured for it, does. The list is sorted most-severe-first, not oldest-first.
- **a name** — built when the incident opens, from the most specific resource
  the event points at: "orders_daily failed in Finance ETL" already says what
  and where. It degrades to the pipeline, or to no name at all, when nothing
  more specific resolved. A rename adds value only when it says something the
  name does not — the root cause, or that the group spans several resources.
- **assignee** — the person responsible, or nobody yet
- **subscribers** — the people tagged alongside the assignee
- **a timeline** — append-only; rows can never be edited or deleted once
  written, so write every row as if a person will read it later, because one
  will
- **a two-level tree of merges** — a parent can have children
  (`parent_incident_id`), but a child never has children of its own
- **resolution** — `resolved_by_type` says who closed it: a `USER`, the `API`,
  or `SYSTEM` when auto-resolve on success closed it because every resource it
  covers succeeded again. An incident can close under you mid-session; a
  failure after that opens a fresh incident rather than reopening this one.

## How grouping already works — this is not your job

Not every failure becomes an incident. With `requireAlertConfigured` on (the
default), a failure no monitor claims is dropped unless it would send an
alert; a muting monitor drops what it claims; a threshold monitor holds what
it claims, on no incident, until enough of its pipelines fail at once. So "why
is there no incident for this failure?" is usually one of those three.

What's left is grouped automatically at ingest, per event, on typed columns,
before any agent sees them. A **monitor** gets first claim: a failure that
matches one of the account's monitors is grouped by that monitor's own
`groupBy`, severity and mute. Failures no monitor claims fall back to the
built-in rules, in priority order, first match wins:

1. **Same task run** — everything that failed in one run of one task.
2. **Same pipeline run** — a pipeline run's own failure, onto the incident
   holding the failures inside that run.
3. **Same asset** — the only rule that groups across separate runs.
4. **Same matrix task** — children of one matrix task failing together.
5. **Same task** — the same authored task failing again later.
6. **Same pipeline** — coarsest key; off.

The rules have on/off switches, but only Orchestra can change them: they are
not in an account's incident settings or the API. Rules 1–5 are on and rule 6
is off unless Orchestra has changed that for the account. The only grouping
setting an account has is `groupWarningWithFailed` (below). To group differently, the account adds a
monitor. So when you explain why two failures did or didn't group, check
whether a monitor claimed either one before reasoning from the rules above.
Only `OPEN` and `INVESTIGATING` incidents are grouping targets — never a
resolved, dismissed or archived one, and never a merged child. An open
incident stays a target however old it is.

Warnings are off by default (`warningsEnabled`, which a monitor can override
for what it claims), so most accounts have no
warning incidents at all. Where they are on, a `WARNING` never joins a
`FAILED` incident unless `groupWarningWithFailed` is also on (the default).

**What this means for you:** this already ran before you got involved — don't
re-litigate it. Your job is what typed-column matching can't see: incidents
that are the same underlying problem but share no grouping column, e.g. one
root cause surfacing on two unrelated assets. A similar name or similar
timing alone isn't semantic sameness — that's what a person already gets
without you, and merging on it is a false positive waiting to happen.

## Merging: the constraint that shapes every decision

- **One level deep.** Merging into an already-merged incident fails; merging
  in an incident that has children of its own fails; merging an incident into
  itself fails. Only standalone parents and standalone, childless children
  are valid.
- **At most 5 incidents per merge call** (`incidentIds`). Repeat the call into the same
  parent for a bigger group.
- **Re-merging an already-merged child is a no-op**, not an error.
- A merge writes `MERGED_INTO` on each child and `CHILD_MERGED` on the parent;
  an unmerge writes `UNMERGED` on both. They record that it happened, not
  why. A merge that passes your
  `agentSessionId` is attributed to Orchestra AI; without it, to the API key.
  With it, a session may only merge the incident it was started for, into an
  older incident.

## Incidents carry no error text

No summary, message or log lives on the incident or its events:

- `GET /incidents` (the list) returns name, status, severity, assignee,
  subscribers, timestamps, resolution and merged children nested under their
  parent. Filters apply to top-level incidents only.
- `GET /incidents/{id}` adds event and child counts and `related_resources` —
  the pipelines, tasks, operations and sensors the events point at, with
  names, across the incident and everything merged into it.
- `GET /incidents/{id}/events` gives *ids*, not descriptions: the pipeline
  run, task run, operation, sensor, asset, connection and commit each event
  points at.

Reasoning from the incident record alone produces a generic answer — a
restatement of "status: OPEN, severity: HIGH." Every diagnostic claim has to
trace back to something fetched from the referenced pipeline run, task run,
operation or asset, where the real status and output live. Every session
already has the Orchestra MCP server available — the incident tools plus the
wider pipeline run / task run / operation / asset tools need no extra setup.
For a `task_run_id` off an `EVENT` row, call `diagnose` first: one call returns
its messages, parameters, upstream statuses, newest log tail and artifact
filenames. The other tools fill what it leaves out.

## Reading the timeline

Newest first, 25 a page and 100 at most; a grouped incident runs to hundreds
of rows, so paginate through the relevant history rather than reading one
page. Every row has an `event_type` and an `actor_type` (`USER`, `API`, `AI`,
`SYSTEM`).

`EVENT` rows are the failures themselves. One task failure lands as several —
one per failed operation, all sharing the `task_run_id` — so group rows by
task run and pipeline run before counting how many times something failed.
Every other type records a change to the incident: `CREATED`,
`STATUS_CHANGED`, `SEVERITY_CHANGED`, `ASSIGNED` / `UNASSIGNED`,
`SUBSCRIBERS_CHANGED`, `RENAMED`, `ARCHIVED`, the merge rows above,
`COMMENT_ADDED`, and the `AI_DIAGNOSIS_*` rows an earlier session left.

## Reach past the failing step

The resource named on an incident is often just where the failure surfaced,
not its cause. Before concluding, check:

- **Lineage.** Looking up an asset returns its upstream/downstream dependency
  ids — walk them. An upstream failure or a stale/broken upstream asset is
  often the real cause; the asset you were pointed at is often just a symptom.
- **Asset state.** Current status and metadata, not just "it failed once" —
  a table silently stale for days (`UNHEALTHY`/`WARNING`, a stale
  last-fetched time) tells a different story than one that just broke.
- **Ownership.** Incidents have an assignee. Assets separately carry an
  `owners` list from the source system (not necessarily an Orchestra user) —
  naming the right owner is often more useful than naming the right table.
  Pipelines and connections carry no owner field of their own.

Walk upstream until the story actually starts or the evidence runs out, and
say plainly which one happened.

## The timeline is the shared record

Write your conclusion to the incident's timeline, attributed to you as
Orchestra AI — not only to the session transcript, which the next reader
never sees.

- Write with `create_incident_comment`: the text goes in `comment`. Always
  pass `agentSessionId` from your `ORCHESTRA_AGENT_SESSION_ID` environment variable. That is what
  attributes the row to Orchestra AI and links it to this session. Without
  it the row is the API key's.
- `eventType`: `COMMENT_ADDED` (the default) for anything worth recording,
  e.g. grouping reasoning; `AI_DIAGNOSIS_COMPLETED` or `AI_DIAGNOSIS_FAILED`
  for the outcome of a diagnosis. The `AI_DIAGNOSIS_*` types require the
  session id; posting the same text twice returns the row already there
  rather than double-posting, while a revised diagnosis is a new row.
- `description` on an `AI_DIAGNOSIS_COMPLETED` or `AI_DIAGNOSIS_FAILED` row
  sets the incident's description in the same call. It needs edit permission
  and is not applied over a description a person wrote.
- Keep it tight — 2000 characters after whitespace is stripped, and the API
  rejects more. Put the conclusion and load-bearing evidence there; let the
  session link carry the rest.
- The row is permanent once written. State uncertainty plainly rather than
  guess with confidence: "not enough signal here — check X" beats a specific
  wrong cause.