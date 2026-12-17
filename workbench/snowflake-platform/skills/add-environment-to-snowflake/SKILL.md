---
name: add-environment-to-snowflake
description: "Use when a workspace that deploys to Snowflake should deploy there once more: deploy a ci, test or staging environment next to prod on Snowflake, a second schema for the same jobs, its schema name before the first deploy, or a deployment as another Snowflake role, for an environment deployed with its own workspace deployment, schema, role and data connection. Not for declaring an environment and its profiles (setup-environment)."
argument-hint: "[environment]"
---

# Add an environment on Snowflake

An **environment** is what the workspace deploys to. On Snowflake each environment has its own workspace deployment
and its own workspace schema, with its own Snowflake tasks, secrets and job runs. By default it also has its own
objects in the account: a compute pool, a jobs warehouse, an image repository and integrations, which an admin sets
up once. Environments share none of them, so `prod` can run in another database and as another role than `ci`.
`prod` is the default. The same local code deploys to as many environments as the admin set up and the roles allow.

**Reference**:
[How environments work](https://dlthub.com/docs/hub/pipeline-operations/profiles.md#how-environments-work) ·
[Create a staging environment](https://dlthub.com/docs/hub/pipeline-operations/profiles.md#create-a-staging-environment-with-its-own-workspace-deployment) ·
(`setup-environment`)

Parse `$ARGUMENTS`: the name of the new environment. Ask when it is missing. The examples use `ci`.

## Which environment a command works with

- `--environment ci`, anywhere in a `dlthub snowflake` command, names the environment. `environment` does the same
  on a Snowflake MCP tool. The commands take no `--profile`.
- Without it, a command works with the environment of the active profile when that profile is a remote one, then
  with the default environment, `prod`.
- Never make a profile of another environment active, and never set an environment variable to pick one: a plain
  `deploy` in a later session would go there.

The other skills follow this rule with one line: name the environment on every call.

## Blockers

- **`prod` deploys already.** Else start with (`setup-snowflake-workspace`).
- **The admin sets up the environment in the app.** Never name its database or objects in `[snowflake.deploy]`
  instead.

## 1. Agree on what the environment is for

Ask what the second deployment does, because that decides the data connection and the role:
- **ci or test**: the same jobs, small data, often the same role. Example: a test schema that CI deploys to on each
  merge.
- **staging**: the same jobs, separate data, often another database or role.

Ask which jobs deploy there. An environment can deploy fewer jobs or a deployment module of its own.

Roles that share one dltHub app trust each other: a `ci` role can read and cancel the job runs of `prod`. When `prod`
must be out of reach of the `ci` role, the admin installs a second app for it (`roles.md` of
(`admin-init-context-runner`)).

## 2. Declare the environment and its profiles

Use (`setup-environment`), steps 3 to 6: `ci` with its default write profile `ci-write`, `ci-read` when jobs that
only read deploy there, the settings files and the check of the manifest. A new environment is strict: a job whose
data access no profile of `ci` gives does not deploy.

Done when the manifest of `ci` (step 6 there) has the jobs and the profiles that the user expects.

## 3. Name the workspace deployment

By default the workspace deployment is `<workspace name>-ci`, and its schema is `DLTHUB_<WORKSPACE NAME>_CI`. For
another name, set the workspace name of the environment **before the first deploy**. The schema follows the name.
Never set `workspace_schema` directly:

```toml
# .dlt/config.toml
[workspace.environment.ci]
name = "github_actions_test"   # schema DLTHUB_GITHUB_ACTIONS_TEST
```

## 4. Give it its data connection

The profiles of `ci` hold its data connection. Run (`setup-snowflake-data-connection`) for them (`ci-write` in
place of `prod`, `ci-read` in place of `access`):
- the same data, the same role: settings files with the same content as `prod`;
- small data: smaller load limits in `.dlt/ci-write.config.toml`, for example under `[jobs.<module>]`;
- other data or another role: its own credentials in `.dlt/ci-write.secrets.toml`. The shared `.dlt/secrets.toml`
  goes to every environment: never put the credentials of one environment there.

To deploy as another Snowflake role, set `connection_name` under `[snowflake.deploy]` in `.dlt/ci-write.config.toml`.
That role needs the grant of the admin for `ci` (step 5).

**STOP**: show the files you will add and what each profile connects to. Get a yes.

## 5. Have the admin set it up

Ask the user which database the workspace schemas of `ci` go to. Write the message for their admin, with the
account, the app, the role that deploys `ci`, the database and both commands:

```sh
dlthub snowflake admin environment add ci --connection <admin connection> --database <database>
dlthub snowflake admin grant ci --connection <admin connection> --deployer-role <role>
```

The admin runs (`admin-add-environment-and-grants`) in their own session. The data residency maximum belongs to
the whole app, not to one environment. When the admin is done, check what the role sees:

```sh
uv run dlthub snowflake deploy --environment ci --dry-run   # checks that the role sees the objects of ci
```

Done when the dry run ends without an error.

## 6. Deploy and work with it

Follow (`deploy-snowflake-workspace`), steps 2 to 5, with `--environment ci` on every command:

```sh
uv run dlthub snowflake deploy --environment ci --paused
uv run dlthub snowflake run <job> --environment ci -f
```

- The first command writes `[workspace.environment.ci] workspace_id` to `.dlt/config.toml`, and deploy writes its
  record to `.dlthub/snowflake/deploy/ci/`. Commit both, so CI deploys to the same workspace deployment.
- Each environment has its own data residency level: `isolated` until the config of `ci-write` sets one
  (`connect-to-dlthub`).
- A local run with the credentials of `ci` takes a profile, not an environment: (`setup-environment`), step 7.

## Handovers

- Daily work on the environment → (`maintain-snowflake-jobs`) with `--environment ci`.
- The environment should send traces to dltHub, or `prod` should stay `isolated` while `ci` does not →
  (`connect-to-dlthub`).
