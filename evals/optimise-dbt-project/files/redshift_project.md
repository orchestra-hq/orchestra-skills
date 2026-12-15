# Repository excerpt: `ops_analytics`

`profiles.yml`
```yaml
ops_analytics:
  target: prod
  outputs:
    prod:
      type: redshift
      host: ops-cluster.abc123.eu-west-1.redshift.amazonaws.com
      port: 5439
      dbname: analytics
      schema: dbt_prod
      threads: 8
```

`dbt_project.yml`
```yaml
name: ops_analytics
profile: ops_analytics
models:
  ops_analytics:
    marts: {+materialized: table}
```

There's no `query-comment` override and no `query_tag`. The cluster is provisioned (not Serverless), and the user can query system tables.
