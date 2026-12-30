---
name: setup-snowflake-data-connection
description: "Use when the user decides where jobs on Snowflake load and read data: the prod profile, another database, role or user, a read-only access profile, or a job fails on Snowflake credentials, for the data connection of the jobs in each profile of an environment. Not for the deploy connection (setup-snowflake-workspace)."
argument-hint: "[destination-name] [database]"
---

# Set up the data connection

The **data connection** is where and as whom the jobs load and read data. It is not the deploy connection of
(`setup-snowflake-workspace`), though by default the two use the same role. Each profile holds one data connection:
`prod` for the jobs that write, `access` for the jobs that only read, `dev` for this machine. Another environment
has profiles of its own, `ci-write` and `ci-read` for example (`add-environment-to-snowflake`): the steps are the
same with them.

**Reference**: [Snowflake destination](https://dlthub.com/docs/dlt-ecosystem/destinations/snowflake.md) ·
[How a job gets its profile](https://dlthub.com/docs/hub/pipeline-operations/profiles.md#how-a-job-gets-its-profile) ·
(`configure-job-profiles`), steps 2 and 3 · (`setup-secrets`) ·
[another-role.md](another-role.md): who the jobs connect as, a separate user, the grants, and what a separate role
does not protect

Parse `$ARGUMENTS`: `destination-name` and `database`, both optional.

## Blockers

- **One question per step, and write nothing until step 7.**
- **Never read a secrets file, `connections.toml` or a key file.** Credentials go through (`setup-secrets`).
- **A run with `prod` writes into the production data.** Run it only after the user agrees (step 6).

## 1. Read the jobs

Read `__deployment__.py` and the job modules it imports. For each job, note:
- its pipeline, the destination it names and the dataset;
- its declared data access: write (the default for a batch job) or read (`@run.job(access={"data": ["read"]})`).

The pipelines must use a **named destination**, for example `destination="warehouse"`, so each profile can say what
`warehouse` means. When a pipeline names a destination type (`destination="duckdb"`), propose the change first, as
(`configure-job-profiles`), step 2, says.

## 2. Show the default data connection

On Snowflake, a destination without credentials uses the connection that Snowflake gives the job:

| | In a job on Snowflake | In a local run with `--profile prod` |
|---|---|---|
| role | the role that deployed (it owns the Snowflake task) | none: name a connection (below) |
| database | the database of the workspace schema | the database of that connection |
| warehouse | the jobs warehouse | the warehouse of that connection |

For local runs with `--profile prod`, name your connection with the fallback (`setup-snowflake-destination`,
step 2): the job on Snowflake then falls back to its mounted connection.

Fill in the real values from `uv run dlthub snowflake info` (`--environment <name>` for another environment). Then
ask: **"The jobs will load into `ANALYTICS` as `DATA_ENGINEER`. Is that where the data should go?"**

- **Yes**: the `prod` profile needs only the destination type. Plan `.dlt/prod.config.toml`:

  ```toml
  [destination.warehouse]
  destination_type = "snowflake"
  ```

  The secrets hold no Snowflake password. Go to step 5.
- **Another database**: step 3. **Another role or user**: step 4.

## 3. Another database

Set only `database` under the credentials of the destination, in the secrets of `prod`. The role and the warehouse
stay the default:

```toml
# .dlt/prod.secrets.toml
[destination.warehouse.credentials]
database = "RAW"
```

The deploying role needs `CREATE SCHEMA` on that database: dlt creates the dataset schemas. Check with
`SHOW GRANTS ON DATABASE RAW;`. When it is missing, the user asks an admin for
`GRANT USAGE, CREATE SCHEMA ON DATABASE RAW TO ROLE DATA_ENGINEER;`.

The container keeps no state: dlt restores the state of each pipeline from its dataset. A pipeline that loads into
another database or dataset starts from scratch there, with a full load. Tell the user before a deployed job moves.

## 4. Another role or user

The jobs then connect as a separate Snowflake user, with its own role and access. Read
[another-role.md](another-role.md) now: what works in a job service, the key pair, the grants and the checks.

- The user creates the Snowflake user, its key pair and its role, or asks an admin for them.
- The credentials go to `.dlt/prod.secrets.toml` with (`setup-secrets`), as placeholders that the user fills in.

## 5. Jobs that only read

Batch jobs that declare read data access, a report or a check for example, get the `access` profile and not `prod`:
(`configure-job-profiles`), step 3. Notebooks and dashboards do not deploy to Snowflake. Ask: **"Some jobs only
read. Should they use a role that can only read?"**

- **Yes**: put a read-only data connection in `.dlt/access.secrets.toml`, as step 4 does for `prod`. The role needs
  `USAGE` on the database and the schemas and `SELECT` on the tables. Tell the user what it does not do: the job
  code still holds the deploying role, so it guards against mistakes, not against the code
  ([another-role.md](another-role.md)).
- **No**: until `access` has settings files, those jobs use `prod`.

## 6. Keep local development local

`dev` stays what it is: DuckDB, or the user's own Snowflake connection (`setup-snowflake-destination`, step 2).
- When `dev` is DuckDB and the workspace has transformations, run (`debug-transformation`, transformations toolkit)
  for the SQL dialect check before the first deploy.
- A local run with `prod` writes into the production data with the local connection:
  `uv run dlthub local run <job> --profile prod`. Name the profile on the call: never set `WORKSPACE__PROFILE`, and
  never make `prod` the active profile for it.

## 7. Show the plan and write

**STOP**: show the user every file you will change, and the role and database each job will use. Get a yes.

```txt
load_github_actions (write)  -> prod   -> ANALYTICS as DATA_ENGINEER (the default connection)
github_report        (read)  -> access -> ANALYTICS as REPORT_READER (key pair, .dlt/access.secrets.toml)
files: .dlt/prod.config.toml (new), .dlt/access.config.toml (new), .dlt/access.secrets.toml (placeholders)
```

Then write the files. Before deploy, no placeholder may be left in the secrets of `prod` or `access`: the
`secrets_list` tool with `profile`, or `uv run dlthub ai secrets list --profile prod`, shows the files of a profile,
and `secrets_view_redacted` their keys without the values.

Done when every profile that a job uses has its settings files and no placeholder.

## Handovers

- Debug the jobs locally → (`define-and-debug-jobs-locally`), (`test-jobs-locally`).
- Deploy → (`deploy-snowflake-workspace`). The data connection of a job is checked for real at its first job run on
  Snowflake.
