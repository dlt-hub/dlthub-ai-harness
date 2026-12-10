---
name: setup-snowflake-workspace
description: "Use when the Snowflake side of a workspace needs its setup before a deployment, a dlthub snowflake command fails on setup, or the user asks what runs on Snowflake today: the deploy connection and role, the workspace name, docker, the Snowflake MCP tools, the data residency levels, for a workspace ready for the SPCS Context Runner. Not for where jobs load data (setup-snowflake-data-connection)."
argument-hint: "[connection-name]"
---

# Set up the workspace for Snowflake

Get one local workspace ready to deploy to Snowflake. At the end, `uv run dlthub snowflake info` shows the
connection, the role and the workspace schema without errors.

**Reference**: `uv run dlthub snowflake info --help` · `README.md` § Getting started, step 4 ·
`docs/ARCHITECTURE.md` § Data residency options and § Limitations

The runner must be installed in the account, the environment set up in the dltHub app, and the user's role granted.
They are admin work: when a step below fails because of them, go to step 6. The app keeps the database, the compute
pool, the jobs warehouse and the integration of each environment, so the workspace names none of them.

**Handed over from another toolkit?** The pipelines or transformation scripts and their destination are in the
session already: carry them into this setup and the job declaration without discovering them again.

## What runs on Snowflake today

Tell the user this before the setup starts, and never promise more.

- **Only batch jobs.** Notebooks, dashboards, apps and MCP servers do not deploy to Snowflake.
- **Only the Isolated residency level.** The data residency option of the dltHub app decides what leaves Snowflake
  and what the workspace gets for it. No setting selects a level: today the app works in the first one only.

| Level | What leaves Snowflake | What you get | Today |
|---|---|---|---|
| Isolated: Snowflake only | nothing | cron schedules, follow-up jobs, an explicit job refresh. No intervals, no freshness signals | yes |
| 1, control plane | the jobs, their triggers and schedules, the job runs with their status | intervals, freshness triggers and constraints, job run observability, alerts, the job DAG | no |
| 2, observability | the traces of pipeline runs, and the logs as an option | pipeline and dataset observability, lineage, log views, the job inspector agent | no |
| 3, agentic context | the code and the configs | background agents, ontologies and taxonomies, data links between workspaces | no |
| 4, dual deployment | access to selected data | jobs on Snowflake and on dltHub compute, data apps, the workspace MCP server | no |

For the jobs of the workspace this means: a job run gets no interval, and a job that declares `freshness` does not
run. (`deploy-snowflake-workspace`), step 1, has what to check in the jobs.

## 1. Check the tools

Deploy builds a docker image on this machine and pushes it to Snowflake, so three tools must work:

```sh
uv run dlthub --version
snow --version
docker info --format '{{.ServerVersion}}'
```

- `uv` or `dlthub` missing: set the workspace up as the dltHub workspace rule says, under **setup**.
- `snow` missing: the user installs the Snowflake CLI (https://docs.snowflake.com/en/developer-guide/snowflake-cli/installation/installation).
- `docker info` fails: the user starts docker. Deploy cannot build images without it.

The workspace runs on `dlt`, `dlthub` and `dlthub-snowflake`, each a dependency in `pyproject.toml`, so that
`uv sync` keeps them. `uv run dlthub ai status` warns when `dlthub-snowflake` is not one and prints the `uv add`
command to run. If `dlthub-client` is installed
(`uv pip show dlthub-client`), remove it: its commands and MCP tools collide with the Snowflake ones. Drop the `hub`
extra from the `dlt` dependency and depend on `dlthub` directly in `pyproject.toml` (`uv remove dlthub-client` if it
is a direct dependency), then run `uv sync`.

## 2. Pick the Snowflake connection

Deploy uses one connection from `~/.snowflake/connections.toml`, a Snowflake connection like the ones a destination
uses (`setup-snowflake-destination`, step 2). Its role is the role that the admin granted: deploy creates the
Snowflake tasks as this role, and the jobs run as it.

**Never read `~/.snowflake/connections.toml` or a key file.** Ask the user for the connection name (`$ARGUMENTS`
when given). If they have none, show them the block to add:

```toml
[dlthub]
account = "MYORG-MYACCOUNT"
user = "JANE"
authenticator = "SNOWFLAKE_JWT"
private_key_file = "~/.snowflake/keys/jane_rsa_key.p8"
role = "DATA_ENGINEER"     # the role that the admin granted
warehouse = "COMPUTE_WH"   # runs the queries of the commands, not the jobs
```

Deploy takes the database from the environment in the dltHub app: the connection needs none. Then test it. The
output shows the account, user and role, not the key:

```sh
snow connection test -c dlthub
```

If the role is not the one the admin granted, the user fixes the connection. Wait until the test passes.

## 3. Name the workspace and the connection

Two settings in `.dlt/config.toml`. The workspace name becomes the name of the workspace deployment and of
the workspace schema (`DLTHUB_<NAME>`):

```toml
[workspace.settings]
name = "github_actions"

[snowflake.deploy]
connection_name = "dlthub"   # else the default Snowflake connection
```

- Pick a short name for what the workspace does. Changing it later creates a new workspace schema.
- If the app has another name than `DLTHUB_ON_SNOWPARK_CONTAINER_SERVICES`, add `dlthub_app = "<app>"` under
  `[snowflake.deploy]`. Add nothing else: the database, `compute_pool`, `warehouse` and
  `external_access_integration` come from the environment in the app. A value there overrides the app's, and only
  the admin decides that.

**STOP**: show the two settings and get a yes before you write them.

## 4. Check the setup

```sh
uv run dlthub snowflake info
```

A plain command works with the environment of the active profile when that profile is a remote one, then with the
default environment, `prod`. For another environment, name it: `uv run dlthub snowflake info --environment <name>`.
The `dlthub snowflake` commands take no `--profile`.

Read the three sections:
- **dltHub**: the environment that the command worked with, the profiles with their data access, the workspace
  deployment (`Remote workspace`) and the organization. Before the first deploy, the workspace deployment has no id
  yet: that is fine.
- **Snowflake connection**: the connection, its account, `Role` and `Warehouse`, which runs the queries of the
  commands, not the jobs.
- **Deployment**: `Environment settings` says where the database and the objects of the jobs come from: the dltHub
  app, `not set up`, which needs the admin (step 6), or `unknown` when the command did not reach the app (the
  `Error` line says why). Then `Database`, `Workspace schema`, `Compute pool`, `Jobs warehouse`, the external access
  integration and the image. A value from `[snowflake.deploy]` says so.

When there is an `Error` line, it says what happened, why and what to run. Do what it says, or go to step 6 when it
names an admin.

## 5. Give Cortex Code the Snowflake tools

The dlt workspace MCP server serves read-only Snowflake tools (`snowflake_info`, `snowflake_list_jobs`,
`snowflake_list_job_runs`, `snowflake_get_run_logs`, `snowflake_list_secrets`) when it runs with the `snowflake`
feature. Each tool takes an `environment` argument, as the commands take `--environment`. Check:

```sh
uv run dlthub ai status
```

It checks the MCP config that this Cortex Code surface reads. When the server is missing or serves no Snowflake
tools, it prints the fix and how to reload, and you do what it says. In the CLI, for example:

```sh
cortex mcp remove dlt-workspace-mcp   # only when it is registered without the snowflake feature
cortex mcp add dlt-workspace-mcp uv run dlthub ai mcp --stdio --features +snowflake
```

In Desktop, the fix is the entry it prints, put into `mcpServers` of `.cortex/mcp.json`. Keep the other servers
there, and commit the file.

## 6. When the fix needs an admin

Errors that name an admin mean the runner is not installed, the environment is not set up in the app, or the role
has no grant. Do not try to work around them, and do not set the names in `[snowflake.deploy]` instead. Write the
user a short message for their admin with:
- the account, the role from step 2 and the environment;
- the command from the error: `make app-init CONNECTION=<admin connection> ENVIRONMENT=<environment>
  DATABASE=<database>` for an environment that is not set up, `make grant-role CONNECTION=<admin connection>
  ENVIRONMENT=<environment> ROLE=<role>` for a missing grant;
- a pointer to `admin/README.md` of the `dlthub-on-snowflake-starter` repository.

The admin can run (`admin-install-spcs-context-runner`) in their own session.

## Next

The workspace is set up. Continue with the workflow: the data connection (`setup-snowflake-data-connection`), then
deploy (`deploy-snowflake-workspace`).
