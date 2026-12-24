---
name: dagster-connections-to-orchestra
description: "Use this skill when converting Dagster code that references resources holding credentials (ConfigurableResource subclasses, EnvVar, integration resources like SnowflakeResource / S3Resource / DbtCliResource, or resources wired into Definitions) to Orchestra. Triggers: any Dagster resource that stores host/login/token/key, any EnvVar used for credentials, or environment-specific resource configuration. Must be read before finalising any Orchestra YAML that contains a connection: field."
---

# Dagster Resources -> Orchestra Connections

## Overview

Dagster stores credentials in **resources** — typically `ConfigurableResource` subclasses (or built-in integration resources like `SnowflakeResource`, `S3Resource`, `DbtCliResource`) wired into `Definitions(resources={...})`, with secret values supplied via `EnvVar`. Orchestra connections serve the same purpose but live outside the pipeline code — set up in the Orchestra UI (Connections -> Integrations), or through the public API / Orchestra MCP — and are referenced by name in pipeline YAML. This skill maps common Dagster resources to their Orchestra equivalents and covers naming, environment patterns, and secrets.

---

## Connection Name Format

```yaml
connection: my_snowflake_12345   # format: descriptive-name_XXXXX (5-digit suffix from UI)
```

The 5-digit suffix is assigned by Orchestra when the connection is created — never invent it. Read it back rather than asking someone to find it: connections are managed through the [public API and the Orchestra MCP server](https://docs.getorchestra.io/docs/core-concepts/tasks/connections#can-i-manage-connections-programmatically) as well as the UI, so listing the workspace's connections returns each one's `descriptive_name_NNNNN` id directly. Fall back to copying it from the UI only where neither is available.

**No resource referenced?** If the `@op`/`@asset` doesn't actually instantiate a credentialed resource — pure computation, no external client, no secrets — don't invent a connection name or a fake env var placeholder just to fill the field:

```yaml
connection: null   # no distinct resource in the source; Orchestra uses the workspace default for this integration
```

Only set a specific `name_XXXXX` or `${{ ENV.VAR }}` when the source code actually references a distinct resource/credential.

**This extends to task parameters that duplicate connection-level scope, too** — e.g. Power BI's `workspace_id`, or any other parameter whose value is also stored on the Orchestra connection itself. If the source code just reads the same single value everywhere (one env var, one resource-level config field) rather than genuinely varying it per task, leave that parameter `null`/omitted and let the connection's own configured value apply. Only carry an explicit value through (literal, input, or `${{ ENV.VAR }}`) when a specific task truly needs to override it — e.g. targeting a different Power BI workspace than the one configured on the connection.

For environment-specific connections:

```yaml
connection: ${{ ENV.SNOWFLAKE_CONNECTION_NAME }}
```

Set `SNOWFLAKE_CONNECTION_NAME=my_snowflake_12345` in Orchestra's environment settings.

---

## Resource Type Mapping

### Databases

| Dagster resource | Orchestra connection type | Key fields |
|---|---|---|
| `PostgresResource` / `dagster-postgres` | **Postgres** | host, port, database, user, password |
| `SnowflakeResource` (`dagster-snowflake`) | **Snowflake** | account, warehouse, database, role, user, password/key pair |
| `DatabricksClientResource` (`dagster-databricks`) | **Databricks** | host (workspace URL), token |
| `BigQueryResource` (`dagster-gcp`) | **GCP Big Query** | service account JSON |
| `S3Resource` (`dagster-aws`) | **AWS** | access key ID, secret, region |
| `ADLS2Resource` (`dagster-azure`) | **Azure** | tenant, client ID, client secret |
| `MSSQL` via pyodbc | **SQL Server** | host, port, database, user, password |
| `RedshiftClientResource` (`dagster-aws`) | **AWS Redshift** | host, port, database, user, password |
| `MotherDuckResource` (`dagster-motherduck`) | **MotherDuck** | token |

### Data Integration

| Dagster resource | Orchestra connection type | Notes |
|---|---|---|
| `AirbyteCloudResource` | **Airbyte Cloud** | API key |
| `AirbyteResource(host=,port=)` | **Airbyte Server** | host URL + API key |
| `FivetranResource` | **Fivetran** | API key + secret |
| `DbtCliResource` / `DbtProject` | **dbt Core** | Git repo URL + branch + warehouse creds |
| `CensusResource` | **Census** | API token |
| `HightouchResource` | **Hightouch** | API key |
| `HexResource` | **Hex** | API token |

### Notifications

| Dagster resource | Orchestra connection type | Notes |
|---|---|---|
| `SlackResource` | **Slack** | Bot Token (`xoxb-...`) or Incoming Webhook |
| `PagerDutyService` (`dagster-pagerduty`) | **PagerDuty** | integration key |
| `MSTeamsResource` (`dagster-msteams`) | **Microsoft Teams** | Incoming Webhook URL |
| email / SMTP | **Email** | SMTP host, port, login, password |

### Infrastructure & Protocol

| Dagster resource | Orchestra connection type | Notes |
|---|---|---|
| `SSHResource` (`dagster-ssh`) | **Linux SSH** | host, port, username, private key |
| `SSHResource` (Windows OpenSSH) | **Windows SSH** | host, port, username, key/password |
| `SFTPResource` / `sftp_resource` | **SFTP** | host, port, username, key or password |
| `requests` in an `@asset` (HTTP) | **HTTP** | base URL, optional auth headers |
| `TableauCloudWorkspace` | **Tableau Cloud** | server URL, site, PAT |

---

## Secrets Handling

**Never hardcode credentials in YAML.** All credentials go in the Orchestra connection — the YAML references only the connection name.

```yaml
# Correct
task-001:
  integration: SNOWFLAKE
  integration_job: SNOWFLAKE_RUN_QUERY
  connection: snowflake_prod_12345
  parameters:
    statement: 'SELECT 1'
```

`AWS_SECRETS_MANAGER` and `AZURE_KEY_VAULT` are credential stores a connection reads from, not task integrations — neither has an `integration_job`, so there is no task that fetches a secret mid-run for a later task to consume. A resource that resolves its credential from one of them is handled on the connection, below.

### Credentials already held in a secret store

A resource that resolves its secret at runtime from a secret store — `SecretsManagerResource` / `secretsmanager_resource` (`dagster-aws`), or an `azure-keyvault-secrets` client wrapped in a `ConfigurableResource` — usually needs no re-keying at all. An Orchestra connection can read its own credentials straight out of **AWS Secrets Manager** or **Azure Key Vault**:

- Create the Orchestra connection to the store first. A store only appears in the target connection's **Credential Store** dropdown once a connection to it exists.
- On the target connection, set **Credential Store** to that store and identify the secret — the **Secret ARN** for AWS Secrets Manager, the **secret name** for Azure Key Vault.
- The secret's value must be a JSON object holding exactly the keys that integration expects — the parameter IDs from its **Authentication parameters** table, and every required one, not only the sensitive fields. In Azure Key Vault, that whole object is the secret's value — don't split it into one vault secret per field.
- Orchestra reads the secret when the connection is saved and rejects it if it can't be read or its keys don't match, so a wrong key set surfaces there rather than at run time. After that it reads the latest version on each use, so rotating the secret in the store needs no change in Orchestra.

Only those two stores work this way; a resource backed by Hashicorp Vault or GCP Secret Manager still means a manual re-entry. Both store integrations are in beta, so confirm they're enabled on the account before planning the migration around them. See [External secret storage](https://docs.getorchestra.io/docs/core-concepts/tasks/connections#external-secret-storage) and [Azure Key Vault](https://docs.getorchestra.io/docs/integrations/azure_key_vault).

---

## Linked Connections — Link, Don't Copy

A `SnowflakeResource` injected into an `@op` that also runs arbitrary Python becomes a `PYTHON_EXECUTE_SCRIPT` task (see `python-dagster-to-orchestra`), which needs those warehouse credentials at runtime.

**Decision rule:** if the credential already exists as its own Orchestra connection — the Snowflake/Postgres/AWS connection from the table above — **link** it on the Python/dbt Core connection (**Linked connections** on that connection's form) instead of copying its user/password into that connection's **Secrets**. One credential, one place to rotate it.

Each linked connection's fields arrive as environment variables named `<INTEGRATION>__<CONNECTION_ID>__<FIELD>`: every part upper-cased, each run of non-alphanumeric characters collapsed to a single `_`, and the parts joined by a **double** underscore. `<CONNECTION_ID>` is the id the YAML's `connection:` field uses (it survives renames), and `<FIELD>` is the field's ID from that integration's **Authentication parameters** table — so a Snowflake connection `prod_12345` exports `SNOWFLAKE__PROD_12345__SNOWFLAKE_PASSWORD`.

- Python reads them via the pre-installed SDK: `orchestra.get_linked_connection("snowflake", connection_id="prod_12345")`, keyed by field ID.
- dbt Core reads them in `profiles.yml`: `{{ env_var('SNOWFLAKE__PROD_12345__SNOWFLAKE_PASSWORD') }}`.
- A linked connection that has been deleted, or whose credentials can't be decrypted, is **skipped silently** — its variables are simply absent. Check a variable exists rather than assuming it.
- Linking is also what opens an approved private connection for a task on Orchestra-hosted compute (MariaDB today); private connections are not opened for connections that aren't linked.
- An **Azure** connection is the exception to the field-ID rule above. On its federated-credential path it stores no secret, and a task linked to it is handed a generated token as `AZURE__<CONNECTION_ID>__FEDERATED_TOKEN`, plus `__CLIENT_ID` and `__TENANT_ID`; on its client-secret path it exports `AZURE__<CONNECTION_ID>__CLIENT_SECRET` and no token. Prefer the federated credential when re-keying a service principal — it is the one credential here with nothing to rotate. Details, including why `DefaultAzureCredential()` will not find the token, are in [yaml-authoring.md](../../../orchestra/references/orchestra/pipeline/yaml-authoring.md) and on [Azure](https://docs.getorchestra.io/docs/integrations/azure). The integration is in beta.
- A **Secret** connection is the exception in the other direction. It holds arbitrary key/value pairs for a credential that has no integration of its own, and each of its keys arrives as an environment variable of **exactly that name** — no integration or connection-ID prefix — with every value masked in task logs. Reach for it only when no integration connection fits: a credential that has one belongs on that connection, where the field IDs and the integration's own behaviour come with it.
- **Two linked connections that set the same variable stop the task from starting** — the run fails before any code executes, rather than one value quietly winning. Every prefixed name carries its own connection's ID, so in practice this is a Secret-connection problem: name its keys specifically enough to stay unique across every connection linked to the same Python/dbt Core connection, and never reuse a key name to override another connection's value. Note that this fails loudly, unlike a deleted or undecryptable connection, which is skipped silently.

Full reference: [Linked connections](https://docs.getorchestra.io/docs/integrations/python#linked-connections) (same section on [dbt Core](https://docs.getorchestra.io/docs/integrations/dbt_core#linked-connections)).

---

## Multi-Environment Pattern

```yaml
pipeline:
  stage-001:
    tasks:
      task-001:
        integration: SNOWFLAKE
        integration_job: SNOWFLAKE_RUN_QUERY
        connection: ${{ ENV.SNOWFLAKE_CONN }}
        parameters:
          statement: 'SELECT * FROM orders LIMIT 10'
```

In Orchestra: Settings -> Environments -> set `SNOWFLAKE_CONN=snowflake_dev_11111` in dev and `snowflake_prod_22222` in prod. This mirrors how Dagster swaps resources per deployment/environment.

**Enforce the split, don't just rely on it.** Pointing `SNOWFLAKE_CONN` at a different connection
per environment keeps dev off production *by convention* — a task that hardcodes the prod
connection id still reaches production from a dev run. Restrict the production connection to the
production environment (**Allowed environments** on the connection, or **Connection
restrictions** on the environment's **Configuration** tab) and the platform enforces it: a task
whose connection isn't allowed in the run's environment is **skipped**, with the allowed
environments named in its message. A connection with no allowed environments is usable
everywhere, which is how every existing connection behaves, so this is opt-in per connection.
Note the skip — the run doesn't fail, so a migration verified only by "the pipeline went green"
can hide a task that never ran. See
[restricting a connection to environments](https://docs.getorchestra.io/docs/core-concepts/tasks/connections#restricting-a-connection-to-environments).

---

## Dagster EnvVar / Config -> Orchestra inputs:

Non-credential config (a table name, an environment flag) supplied via `EnvVar` or a `Config` field should become `inputs:`:

```python
# Dagster
class Cfg(Config):
    target_table: str = "orders"
```

```yaml
# Orchestra
inputs:
  target_table:
    type: string
    default: orders

pipeline:
  stage-001:
    tasks:
      task-001:
        parameters:
          statement: 'SELECT * FROM ${{ inputs.target_table }}'
```

---

## Connection Setup Checklist

- [ ] Identify each Dagster resource and the secret(s) it holds
- [ ] Find the equivalent Orchestra connection type above
- [ ] Create the connection in Orchestra — UI (Connections -> Integrations -> New integration), or the public API / Orchestra MCP, which is the faster route when a `Definitions` block wires up many resources at once
- [ ] If the resource resolves its secret from AWS Secrets Manager or Azure Key Vault, point the connection at that store via **Credential Store** instead of re-keying the value
- [ ] Note the full connection name including the 5-digit suffix — read it from the create response or by listing connections, not by hand
- [ ] Replace placeholder `connection: <name>` with the real name
- [ ] For environment-specific resources, set env vars and use `${{ ENV.VAR }}`
- [ ] Never put credentials/tokens in the YAML

---

## Gotchas

- **5-digit suffix is required** — `connection: snowflake_prod` fails; use `snowflake_prod_12345`.
- **Dagster resources are not the connection** — the resource holds config in code; the Orchestra connection holds the same credentials in Orchestra. Managing that connection through the API or MCP is not the same as putting it back in code: the secret values are still supplied at creation, never committed.
- **dbt Core connections are special** — store both Git repo and warehouse credentials. One per repo+warehouse.
- **Snowflake resource fields** — map directly to Orchestra Snowflake connection fields.
- **GCP service account** — paste the full JSON into the GCP connection key field.
- **Airbyte Cloud vs Server** — `AirbyteCloudResource` -> Cloud connection; `AirbyteResource(host=,port=)` -> Server connection.
- **Don't copy a warehouse credential into a Python/dbt connection's Secrets** — if it already exists as its own Orchestra connection, link it and read the injected `<INTEGRATION>__<CONNECTION_ID>__<FIELD>` variables instead.
- **A secret store already in play may remove the re-key entirely** — if the resource reads from AWS Secrets Manager or Azure Key Vault, propose **Credential Store** on the Orchestra connection before telling the user to re-enter the value by hand.
- **`EnvVar`** — secrets -> connection; non-secret config -> `inputs:`.

## References

- Orchestra connections: https://docs.getorchestra.io/docs/core-concepts/tasks/connections
- Managing connections programmatically (public API and MCP): https://docs.getorchestra.io/docs/core-concepts/tasks/connections#can-i-manage-connections-programmatically
- Orchestra external secret storage: https://docs.getorchestra.io/docs/core-concepts/tasks/connections#external-secret-storage
- Orchestra linked connections: https://docs.getorchestra.io/docs/integrations/python#linked-connections
- Orchestra environments: https://docs.getorchestra.io/docs/core-concepts/environments
- Dagster resources: https://docs.dagster.io/concepts/resources
