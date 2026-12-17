---
name: setup-snowflake-workspace
description: "Use when the Snowflake side of a workspace needs its setup before a deployment, a dlthub snowflake command fails on setup, or the user asks what runs on Snowflake today: the deploy connection and role, the workspace name, docker, the Snowflake MCP tools, for a workspace ready for the SPCS Context Runner. Not for where jobs load data (setup-snowflake-data-connection) or what goes to dltHub (connect-to-dlthub)."
argument-hint: "[connection-name]"
---

# Set up the workspace for Snowflake

Get one local workspace ready to deploy to Snowflake. At the end, a dry run of deploy passes with the role that the
admin granted.

**Reference**: [Snowflake CLI](https://docs.snowflake.com/en/developer-guide/snowflake-cli/installation/installation) ·
[Profiles and environments](https://dlthub.com/docs/hub/pipeline-operations/profiles.md) ·
[MCP in Cortex Code](https://docs.snowflake.com/en/user-guide/cortex-code/cortex-code-mcp)

Parse `$ARGUMENTS`: `connection-name` (optional), the Snowflake connection that deploys.

**Handed over from another toolkit?** The pipelines or transformation scripts and their destination are in the
session already: carry them into this setup and the job declaration without discovering them again.

## Blockers

- **The admin sets up the account**: the dltHub app, the environment in the app and the grant of the user's role.
  The app keeps the database, the compute pool, the jobs warehouse and the integration of each environment, so the
  workspace names none of them. When a step fails on them, go to step 6.
- **Never read `~/.snowflake/connections.toml` or a key file.** Ask for the name of the connection.
- **Promise only what runs on Snowflake today.** Only batch jobs deploy: no notebooks, dashboards, apps or MCP
  servers. At `isolated`, the default data residency, nothing leaves Snowflake: cron schedules, follow-up jobs and
  an explicit refresh work, but a job run gets no interval and no freshness check. dltHub orchestration and
  observability work up to the maximum that the admin sets (`connect-to-dlthub`).

## 1. Check the tools

Deploy builds a docker image on this machine and pushes it to Snowflake:

```sh
uv run dlthub --version
snow --version                              # the Snowflake CLI
docker info --format '{{.ServerVersion}}'   # docker runs
docker buildx version                       # 0.26 or later
uv run dlthub ai status                     # the packages of the workspace and the MCP config
```

- `uv` or `dlthub` missing: set the workspace up as the dltHub workspace rule says, under **setup**.
- `snow` missing: the user installs the Snowflake CLI (Reference). docker stopped, or buildx older than 0.26: the
  user starts or updates docker. A CI runner without docker builds the image itself: `workspace-image.md` of
  (`deploy-snowflake-workspace`).
- `ai status` warns about the packages: do what it says, then `uv sync`.

Done when every command prints a version and `ai status` has no warning about the packages.

## 2. Pick the Snowflake connection

Deploy uses one connection from `~/.snowflake/connections.toml`, like the ones a destination uses
(`setup-snowflake-destination`, step 2). Its role is the role that the admin granted, never `ACCOUNTADMIN`: deploy
creates the Snowflake tasks as this role, and every job runs with all its rights. Ask the admin which role: one team
role for all workspaces, or, for production, one role per workspace and environment that only a CI service user
holds. Ask for the name of the connection (`$ARGUMENTS` when given). When the user has none, show the block to add:

```toml
[dlthub]
account = "MYORG-MYACCOUNT"
user = "JANE"
authenticator = "SNOWFLAKE_JWT"
private_key_file = "~/.snowflake/keys/jane_rsa_key.p8"
role = "DATA_ENGINEER"     # the role that the admin granted
warehouse = "COMPUTE_WH"   # runs the queries of the commands, not the jobs; deploy takes the database from the app
```

- The commands connect without secondary roles: a grant that the user holds only through a secondary role does not
  count.
- Every command opens one connection. With single sign-on and no token cache, each one opens the browser. A key pair
  (`SNOWFLAKE_JWT`) opens none. `run <job> -f` deploys, runs and follows in one command, and the MCP server keeps its
  connection.

```sh
snow connection test -c dlthub   # the account, the user and the role; never the key
```

Done when the test passes with the granted role. Another role: the user fixes the connection.

## 3. Name the workspace and the connection

Two settings in `.dlt/config.toml`. The workspace name names the workspace deployment and the workspace schema
(`DLTHUB_<NAME>`):

```toml
[workspace.settings]
name = "github_actions"      # short, for what the workspace does

[snowflake.deploy]
connection_name = "dlthub"   # else the default Snowflake connection
```

- Pick the name once. A new name later deploys a new workspace deployment into a new schema, and the Snowflake tasks
  of the old schema keep their schedules: pause them first (`maintain-snowflake-jobs`).
- An app not named `DLTHUB_ON_SNOWPARK_CONTAINER_SERVICES`: add `dlthub_app = "<app>"` to `[snowflake.deploy]`.
- Add nothing else. `database`, `compute_pool`, `warehouse` and `image_repository` only change the objects of an
  environment that the admin set up, and the admin decides them. The workspace's own integration
  (`egress_hosts` or `workspace_integration`) is (`deploy-snowflake-workspace`), step 6.

**STOP**: show the settings and get a yes before you write them.

## 4. Check the setup

```sh
uv run dlthub snowflake info               # the connection, the role, the environment and its workspace schema
uv run dlthub snowflake deploy --dry-run   # checks that the role sees the app and the objects of the environment
```

`info` does not check the grants. The dry run checks that the role sees the app, the pool, the warehouse and the
integrations, and it creates no objects. A missing `EXECUTE TASK` or privilege on the database shows only at the
first deploy. An error says what to run: do it. One that names an admin: step 6.

The first command connects the workspace to the dltHub app and writes the ids that the app gave to
`.dlt/config.toml`. Commit it, so CI and the other users reach the same workspace deployment. Commit
`.dlthub/snowflake/deploy/` too: the Dockerfile and the record of each deploy. Never commit a secrets file: deploy
pushes the secrets to Snowflake from the machine that deploys.

Done when the dry run ends without an error.

## 5. Give the agent the Snowflake tools

The dlt workspace MCP server serves read-only Snowflake tools with its `snowflake` feature. `uv run dlthub ai status`
checks the MCP config of Cortex Code and prints the fix: do it. Cortex Code Desktop reads `.cortex/mcp.json` of the
project: commit it. Another agent: `uv run dlthub ai toolkit install snowflake-platform --overwrite`.

Done when the Snowflake tools answer for this workspace. They load after the server restarts: ask the user to reload
it or to restart the session.

## 6. When the fix needs an admin

Never work around an admin error, and never set the names of objects in `[snowflake.deploy]` instead. Write the
user a short message for their admin: the account, the app, the role of step 2, the environment, and the command
that the error printed. Name the admin skill that the admin runs in their own session:

- the app is not installed or not set up → (`admin-init-context-runner`);
- another environment is not set up, or the role has no grant on it → (`admin-add-environment-and-grants`);
- the app links no organization, or the level is more than the maximum → (`admin-link-and-set-data-residency`);
- the app is older than `dlthub-snowflake` uses → (`admin-upgrade-context-runner`).

A newer app is the user's: `uv sync --upgrade-package dlthub-snowflake`. A new `dlthub-snowflake` deploys only on
the base image of its own version, which the admin pushes to each environment (`admin-upgrade-context-runner`).

## Handovers

- The workspace is set up → (`setup-snowflake-data-connection`), then (`deploy-snowflake-workspace`).
- A second environment, ci or staging → (`add-environment-to-snowflake`).
- Orchestration or observability in dltHub → (`connect-to-dlthub`).
