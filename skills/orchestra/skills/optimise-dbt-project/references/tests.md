# Slow and inefficient tests

## Rank first

Rank query history filtered to `node_id` starting with `test.`, ordered by compute. Read the compiled test SQL in `target/compiled/…` to see what actually runs.

- A test that costs about as much as the model it tests is a finding.
- A test that costs more than its model is a priority.
- dbt runs every test on every build. Cost per run × runs per day is what counts.

## Fixes by test type

| Test | Typical problem | Fix |
|---|---|---|
| `relationships` | Scans the whole child and anti-joins to the parent on every run | `config: where:` restricting the child to the recent window (`<date_col> >= current_date - N`). Older rows were validated on earlier runs. |
| `unique` / `dbt_utils.unique_combination_of_columns` | `group by` over every row; multi-column versions are the worst | Same `where` window on incremental models. Align the physical layout (cluster/sort key) with the tested columns. Prefer one hashed key with `unique` over a 4-column combination test. |
| `not_null` | Usually cheap, but one query per column | Use the adapter's batching where available (dbt v2 `batch_tests`). Otherwise leave it. |
| `accepted_values` | Full column scan | `where` window on incremental models. Drop it if the column comes from a `case` with a fixed set of outputs. |
| `dbt_utils.expression_is_true` | Full scan for a row-level predicate | `where` window. Drop it if the model's SQL already guarantees the predicate. |
| `dbt_utils.equality`, row-count comparisons | Compares whole tables | `compare_columns`, a `where` window, or move to a slower cadence if it's diagnostic |
| Custom singular tests | `not in (subquery)`, correlated subqueries, self-joins, `select *` | Rewrite with `left join … where right.key is null` / `not exists`, `qualify` or `except`. Filter to the window that can change. `not in` is also wrong when the subquery returns nulls. |

## Table-side fixes that speed tests up

- Cluster or sort on the tested key. It helps `unique`/`relationships`, and usually the model's own consumers too.
- For incremental models, only the reprocessed window can have new failures, so the `where` config is safe there.
- **Uniqueness by construction**: when the model ends in a dedupe on the key, keep the `unique` test as cheap insurance, but scope it.

## Tests to question, not just speed up

- Tests on pass-through staging views that are re-tested on the model built from them.
- `not_null` on a column built with `coalesce(…, literal)`.
- Tests duplicating a model contract or constraint the warehouse already enforces.
- Diagnostic tests running on every build when their inputs change weekly. Move them to a slower selector or tag, and say who loses what.

Use `severity: warn` vs `error` deliberately. Changing severity doesn't change cost.
