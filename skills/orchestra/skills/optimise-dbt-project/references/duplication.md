# Duplicated logic

The goal is to find work computed more than once per build, where computing it once and reading it many times is cheaper. Duplication only matters for cost when it's expensive. A repeated cheap expression is a maintainability note, not a cost finding, so say which kind each finding is.

## How to find it

1. **Shared parent sets.** Group models by their `depends_on.nodes` in the manifest. Several models with the same 2–3 parents are likely re-joining the same things.
   ```bash
   jq -r '.nodes[] | select(.resource_type=="model") |
     [.name, (.depends_on.nodes | sort | join(","))] | @tsv' target/manifest.json |
     sort -k2 | awk -F'\t' '{c[$2]=c[$2]" "$1} END {for (k in c) if (split(c[k],a," ")>1) print k" ->"c[k]}'
   ```
2. **Repeated CTE bodies.** In `target/compiled/`, extract each CTE body, normalise it (lowercase, collapse whitespace) and compare. Report bodies that appear in two or more models. Near-duplicates count too, e.g. the same `from X join Y on k` with different column lists.
3. **Repeated aggregations.** The same `group by` over the same input in several models, e.g. per-customer daily totals.
4. **Repeated dedupe.** The same "latest row per key" (`row_number() … = 1`, `qualify`, `distinct on`) over the same input in several models. One model should own it.
5. **Repeated expensive expressions.** JSON or regex parsing, surrogate-key hashing, timezone conversion, URL parsing, and identity-resolution joins rebuilt inline.
6. **Repeated full reads of a big table.** Query history shows many dbt nodes each scanning roughly the whole table, often with the same filter or join.

## Fixes

- **Shared join, aggregation or dedupe**: extract it into an intermediate model. Materialise it as a table when two or more consumers are expensive, so the cost is paid once per build rather than once per consumer. A view or ephemeral model saves nothing, because it's re-executed by every consumer.
- **Expression-only duplication** (no table scan): a macro. Say that this is a maintainability fix, not a compute saving.
- **Children each filtering the same big table the same way**: a narrower pre-filtered or pre-aggregated intermediate model, or fix the parent's physical layout (`physical-layout.md`).

Check the extraction doesn't change grain or semantics. Diff row counts and key aggregates before and after.

## Overlap with dbt_project_evaluator

If it's installed, `fct_duplicate_sources`, `fct_rejoining_of_upstream_concepts`, `fct_multiple_sources_joined` and `fct_model_fanout` already flag the structural side. Reference them, and only add cost evidence.
