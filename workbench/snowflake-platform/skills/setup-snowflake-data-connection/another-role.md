# Who the jobs connect as

Read this when the jobs on Snowflake should load or read as another role or user than the one that deploys, or when
the user asks what a separate role protects: steps 3 to 5 of `setup-snowflake-data-connection`.

## The mounted connection

Snowflake mounts a connection into every job service. It is the session of a service user that Snowflake creates
for that job service, and this user can use only the role that owns the job service and `PUBLIC`. The deploying role
owns the job service, so a destination without credentials loads as the deploying role, into the database of the
workspace schema, on the jobs warehouse. On this machine there is no mounted connection: a local run names one.

## Overrides that work in a job service

- **`database`** alone: the job keeps the mounted session and loads into that database. The deploying role needs
  `CREATE SCHEMA` on it.
- **`warehouse`** alone: the same, on a warehouse that the deploying role can use.
- **`role`** alone does not work: the service user cannot take another role. Use a separate user.
- **`connection_name`**: only with `allow_default_connection_fallback = true` (`setup-snowflake-destination`,
  step 2). The container has none of the user's connections, so the job falls back to the mounted one.
- **Explicit credentials** of a separate user: the job connects to the account like any client. This is the way to
  load or read as another role.

## A separate user with a key pair

Key-pair auth works in a container: there is no browser and no MFA prompt. The private key goes into the secrets,
not into a file path, because the container has no key files:

```toml
# .dlt/prod.secrets.toml (or .dlt/access.secrets.toml): placeholders, the user fills in the values
[destination.warehouse.credentials]
host = "MYORG-MYACCOUNT"          # the account identifier
username = "DLT_LOADER"
role = "LOADER"
warehouse = "LOADER_WH"           # a warehouse that the role can use; it runs the load queries
database = "RAW"
private_key = "<the PEM text of the private key, or its base64>"
private_key_passphrase = "<only when the key is encrypted>"
```

Write them with (`setup-secrets`): it writes placeholders, the user pastes the values into the file in their editor.
Never ask for the key in the chat, and never read the file.

## Grants for a loading and a reading role

The user or an admin runs these for the new role. Show them, do not run them without a yes:

```sql
-- write (prod)
GRANT USAGE ON DATABASE RAW TO ROLE LOADER;
GRANT CREATE SCHEMA ON DATABASE RAW TO ROLE LOADER;
GRANT USAGE ON WAREHOUSE LOADER_WH TO ROLE LOADER;
-- read only (access)
GRANT USAGE ON DATABASE RAW TO ROLE REPORT_READER;
GRANT USAGE ON ALL SCHEMAS IN DATABASE RAW TO ROLE REPORT_READER;
GRANT SELECT ON FUTURE TABLES IN DATABASE RAW TO ROLE REPORT_READER;
GRANT USAGE ON WAREHOUSE REPORT_WH TO ROLE REPORT_READER;
```

The role that loads owns the dataset schemas that dlt creates. A read-only role needs `SELECT` on the tables of
those schemas: grant it on future tables in each schema once the schemas exist.

## How credentials and egress reach the job

- Deploy pushes every secrets file of the environment as a Snowflake secret in the workspace schema: the file of
  each profile of the environment and the shared `.dlt/secrets.toml`. The shared file goes to every environment, so
  the credentials of one environment belong in the file of its profile.
- The job reads the secrets in its own session and keeps them in memory, with the file of its profile on top.
- The job service reaches the account host through its external access integrations, like any other host. As the
  setup creates it, the integration of the environment allows every host on port 443. When the admin narrowed it,
  another integration must allow the account host: `job-instance.md` of (`deploy-snowflake-workspace`).

## What a separate role does not protect

- **The job code still holds the deploying role.** The mounted connection is in every job service, whatever the
  destination uses. A separate user changes what dlt loads and reads as, not what the code and its packages can
  do: read and drop the tables of the deploying role, read its secrets, change its tasks. A read-only profile
  guards against mistakes, not against the code.
- **The key of the separate user is readable by the deploying role.** It is a Snowflake secret in the workspace
  schema: the deploying role, every role that inherits it, and every job of that role can read it.
- To limit what a job can do, the admin gives the workspace a role of its own (`roles.md` of
  (`admin-init-context-runner`)).

## Check it

- Before deploy, on this machine: (`configure-job-profiles`), step 2, checks the `prod` credentials.
- After deploy: the first job run on Snowflake (`uv run dlthub snowflake run <job> -f`). A failure at connect shows
  the Snowflake error in the log: a wrong key, a missing grant, or a network rule.
