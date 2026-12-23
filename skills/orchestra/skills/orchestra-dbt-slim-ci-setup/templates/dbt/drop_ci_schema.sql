{# macros/drop_ci_schema.sql — drops the PR's CI schema. Reuses generate_schema_name so it always
   matches the schema CI built into. Must be on the default branch: the PR branch may be deleted.
   Run it from the dedicated clean-up pipeline, never from the production dbt task — a successful
   run of that task on the default branch becomes its latest_production, whatever target it used.
   On dbt 1.12+ `dbt run-operation --sql 'drop schema if exists ...'` works without this macro. #}
{% macro drop_ci_schema() %}
    {# Guard: on any other target this would drop that target's own schema, e.g. production.
       If your CI target isn't named `ci`, change it here and in generate_schema_name. #}
    {% if target.name != 'ci' %}
        {{ exceptions.raise_compiler_error("drop_ci_schema only runs on the ci target, not '" ~ target.name ~ "'") }}
    {% endif %}
    {% set schema = generate_schema_name(none, none) | trim %}
    {% do adapter.drop_schema(api.Relation.create(database=target.database, schema=schema)) %}
    {{ log("Dropped schema " ~ schema, info=true) }}
{% endmacro %}
