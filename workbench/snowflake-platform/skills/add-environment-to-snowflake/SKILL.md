---
name: add-environment-to-snowflake
description: "Use when a workspace that deploys to Snowflake should deploy there once more: deploy a ci, test or staging environment next to prod on Snowflake, a second schema for the same jobs, its schema name before the first deploy, or a deployment as another Snowflake role, for an environment deployed with its own workspace deployment, schema, role and data connection. Not for declaring an environment and its profiles (setup-environment)."
argument-hint: "[environment]"
---

# Add an environment on Snowflake

An **environment** is what the workspace deploys to. On Snowflake each environment has its own workspace deployment
and its own workspace schema, with its own Snowflake tasks, secrets and job runs. `prod` is the default. The same
local code deploys to as many environments as the roles allow.

**Reference**: (`setup-environment`) · https://dlthub.com/docs/hub/pipeline-operations/profiles.md · `README.md`
§ Environments and § Add a ci environment

Parse `$ARGUMENTS`: the name of the new environment. Ask when it is missing.

## 1. Agree on what the environment is for

Ask what the second deployment does, because that decides the data connection:
- **ci or test**: the same jobs, small data, often the same role. Example: a test schema that CI deploys to on each
  merge.
- **staging**: the same jobs, separate data, often another database or role.

Also ask which jobs deploy there. An environment can deploy fewer jobs or a deployment module of its own:
(`setup-environment`), step 5.

## 2. Add the environment

Declare the environment and its profiles with (`setup-environment`), steps 3 to 6: `ci` with its default write
profile `ci-write`, and `ci-read` when it deploys jobs that only read.

## 3. Name the workspace deployment

By default the workspace deployment is `<workspace name>-ci` and its schema is `DLTHUB_<WORKSPACE NAME>_CI`. To name it
differently, set the workspace name of the environment **before the first deploy**. The schema follows the name.
Do not set `workspace_schema` directly:

```toml
# .dlt/config.toml
[workspace.environment.ci]
name = "github_actions_test"   # schema DLTHUB_GITHUB_ACTIONS_TEST
```

## 4. Give it its data connection

The profiles of the environment hold its data connection. Run (`setup-snowflake-data-connection`) for the profiles
of this environment (`ci-write` instead of `prod`, `ci-read` instead of `access`):
- the same data, the same role: settings files with the same content as `prod`;
- small data: smaller load limits in `.dlt/ci-write.config.toml`, for example under `[jobs.<module>]`;
- other data or another role: its own credentials in `.dlt/ci-write.secrets.toml`.

An environment can also deploy as another Snowflake role: set `connection_name` under
`[snowflake.deploy]` in the config of its write profile. That role needs the grant of the admin for this
environment (step 5).

**STOP**: show the files you will add and what each profile connects to. Get a yes.

## 5. Have the admin set it up in the dltHub app

The app keeps the database, the compute pool, the jobs warehouse and the integration of each environment, and
deploy reads them from there. Check:

```sh
uv run dlthub snowflake info --environment ci
```

`Environment settings` under **Deployment** says `not set up` until an admin set the environment up, once, and
granted it to the role that deploys:

```sh
make app-init CONNECTION=<admin connection> ENVIRONMENT=ci DATABASE=<database>
make grant-role CONNECTION=<admin connection> ENVIRONMENT=ci ROLE=<role>
```

Ask the user which database the workspace schemas of the environment go to, then write them the message for their
admin from (`setup-snowflake-workspace`), step 6. The admin runs (`admin-install-spcs-context-runner`). Do not name
the database or the objects in `[snowflake.deploy]` instead.

## 6. Deploy and work with it

```sh
uv run dlthub snowflake deploy --environment ci --dry-run
uv run dlthub snowflake deploy --environment ci
uv run dlthub snowflake job list --environment ci
```

- Name the environment on every call: `--environment ci` on a `dlthub snowflake` command, anywhere in it, and the
  `environment` argument on a Snowflake MCP tool. Without it, a call works with the environment of the active
  profile when that profile is a remote one, then with the default environment, `prod`. Never make a profile active
  or set an environment variable to select an environment: (`setup-environment`), step 7.
- A local run with the credentials of the environment takes a profile, after a yes:
  `uv run dlthub local run <job> --profile ci-write`.
- The first deploy writes `[workspace.environment.ci] workspace_id` to `.dlt/config.toml`. Commit it, so CI uses the
  same workspace deployment.
- The deploy record goes to `.dlthub/snowflake/deploy/ci/`.
- The limits of Snowflake hold in every environment: only batch jobs, no intervals, no job with `freshness`
  (`deploy-snowflake-workspace`, step 1).

## Next

Daily work on the environment is (`maintain-snowflake-jobs`) with `--environment ci`.
