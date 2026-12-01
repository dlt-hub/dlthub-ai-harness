---
name: setup-snowflake-destination
description: "Use when a dlt pipeline should load into Snowflake or a load fails there: a connection in connections.toml, key-pair or PAT, 'Account must be specified', 'cannot hold secret values', quoted or lower-case column names, nested data as VARIANT, a leftover _staging dataset, lost grants after a replace, for Snowflake as a destination. Not for tables that another tool created (migrate-existing-tables)."
---

# Set up Snowflake as a dlt destination

**Read first**, on the docs page of the destination:
- [use a connection from `connections.toml`](https://dlthub.com/docs/dlt-ecosystem/destinations/snowflake.md#use-a-connection-from-connectionstoml)
  and [authentication types](https://dlthub.com/docs/dlt-ecosystem/destinations/snowflake.md#authentication-types)
- [nested types](https://dlthub.com/docs/dlt-ecosystem/destinations/snowflake.md#nested-types-array-and-object),
  when step 4 needs them

The docs have the settings and their examples. This skill says what to ask, what to decide before the first load,
and what to check.

## Blockers

- **Never read** a secrets file, `connections.toml` or a key file. Credentials go through (`setup-secrets`).
- **Decide before the first load.** dlt never changes the name or the type of a column that exists. A later change
  means a rebuild of the table (`refresh="drop_resources"`), which drops and reloads it: ask first.
- **A remote profile needs a yes**, as the workspace rule says.

## 1. Look at what exists

- The pipeline, its dataset name and its destination: `snowflake`, or a named destination with
  `destination_type = "snowflake"`.
- The profiles and the destination of each one, for example DuckDB in `dev` and Snowflake in `prod`.
- Do the target tables exist already, created by another tool? Then (`migrate-existing-tables`) comes before the
  first load.

## 2. Connect

Ask where the code runs and how the user signs in. Each profile can connect in its own way.

| The code runs | Use | Ask the user for |
|---|---|---|
| on a developer machine | a Snowflake connection: `connection_name` | the name of the connection. They test it with `snow connection test -c <name>` |
| in a Snowpark container | no credentials: dlt takes the connection that Snowflake mounts | nothing |
| in both | `connection_name` with `allow_default_connection_fallback = true` | the name of the connection |
| as a service user without a connection | a key pair, or a programmatic access token (PAT) when a key pair is not possible | the account identifier, the user, the role, the warehouse, the database |

- The credentials section goes to the **secrets file** of the profile, also when it holds only a connection name.
  In a config file, dlt stops with `cannot hold secret values`. Write it with (`setup-secrets`).
- Next to `connection_name`, set only `database`, `warehouse` and `role`, and only to override the connection.
- `host` is the account identifier, for example `myorg-myaccount`. A URL gives `Account must be specified`.
- Name the role. Without it Snowflake takes the default role of the user, and that can differ between a laptop and
  a job.
- A user behind a network policy, which every PAT user is, connects only from the allowed addresses. A job that
  runs elsewhere needs a fixed egress address from its platform.

Done when this prints the role, the warehouse and the database that the user expects. Tell them all three:

```sh
uv run python -c "import dlt; p = dlt.pipeline('<pipeline>', destination='<destination>', dataset_name='<dataset>'); print(p.sql_client().__enter__().execute_sql('SELECT CURRENT_ROLE(), CURRENT_WAREHOUSE(), CURRENT_DATABASE()'))"
```

## 3. Identifiers

Keep the default naming convention for a new dataset: dlt writes unquoted names, and Snowflake stores them in upper
case. Change it only when the names must match tables that exist (`migrate-existing-tables`), and set the same
convention in every profile: two conventions give two schemas for one pipeline. A case-sensitive convention such as
`sql_cs_v1` makes dlt quote the names, and `"CompanyName"` is then another column than `COMPANYNAME`.

## 4. Nested data

Ask how the user wants to read nested data, and decide before the first load:

| The user wants | Do |
|---|---|
| child tables for lists, flattened columns for objects | nothing, it is the default |
| one `VARIANT` column | give the column the `json` type with a column hint |
| typed `ARRAY`, `OBJECT` and `MAP` columns | set `use_nested_types = true` under `[destination.snowflake]` |

For typed columns dlt needs the Arrow type of the column: load Arrow data as parquet, or declare a `pyarrow` schema
in `columns` and load as jsonl. Tell the user what they sign up for:
- the docs mark it as experimental;
- a typed column never goes back to `VARIANT`, and the type of a field never changes. New fields are added;
- field names are not normalized and are case-sensitive;
- with jsonl, every declared field must be in every record, with `null` for a missing value.

## 5. Staging and replace

- `merge` and `replace` loads create the dataset `<dataset>_staging`. The role needs `CREATE SCHEMA` on the database
  for it, and for the dataset itself. `truncate_staging_dataset = true` under `[load]` empties it after each load.
- The `staging-optimized` replace strategy drops each table and clones it from staging, so the grants on the table
  are lost at every load. Set `enable_atomic_swap = true`, or use another strategy:
  [atomic swap replacement](https://dlthub.com/docs/dlt-ecosystem/destinations/snowflake.md#atomic-swap-replacement).

## 6. Verify

Run the pipeline once, then read the columns in Snowflake, not only the dlt trace:

```sql
SELECT table_name, column_name, data_type
FROM <DB>.INFORMATION_SCHEMA.COLUMNS
WHERE table_schema = '<DATASET>'
ORDER BY table_name, ordinal_position;
```

Done when no name is quoted or in mixed case, and nested data has the shape of step 4.

## Known failures on Snowflake

| Error or symptom | Cause | Fix |
|---|---|---|
| `cannot hold secret values` | the credentials section is in a config file | move it to the secrets file of the profile |
| `Account must be specified` | a URL in `host` | the account identifier |
| `Non-nullable column '_DLT_LOAD_ID' cannot be added to non-empty table` | dlt loads into a table that it did not create | (`migrate-existing-tables`) |
| two columns that differ only in case | a case-sensitive naming convention, or another convention in one profile | the default convention, the same in every profile |
| roles lose access to a table after a `replace` load | `staging-optimized` drops and clones the table | `enable_atomic_swap = true`, or another replace strategy |

## Handovers

- The load works → back to the skill that sent you here.
- Variant columns `<column>__V_<TYPE>`, timestamps that dlt detects wrongly, too many nested tables →
  `schema-and-types.md` of (`troubleshoot-pipeline-run`).
- Tables that another tool created → (`migrate-existing-tables`).
- The model in Snowflake → (`create-snowflake-dynamic-tables`), (`create-snowflake-semantic-view`).
