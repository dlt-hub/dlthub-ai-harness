---
name: admin-install-spcs-context-runner
description: "Use when an admin wants to check, install, upgrade, uninstall or wipe the SPCS Context Runner in Snowflake: the dltHub app (version, listing), an environment (prod, ci) with its database, compute pool and jobs warehouse, a role's grants, or a dlthub snowflake command says an admin must set one up. Inventories the account and shows the plan before changing it. Not for a user's workspace (setup-snowflake-workspace)."
argument-hint: "[admin-connection] [environment] [role]"
---

# Set up the SPCS Context Runner (admin)

An account admin installs the dltHub app once per account, sets up every environment once, and grants the roles
that deploy workspaces. The app keeps the settings of each environment (its database, compute pool, jobs warehouse
and integration), and every `dlthub snowflake` command and `make grant-role` read them from there. Users cannot do
this for themselves: their errors point here.

**Check, show, then change.** Steps 1 to 3 only read. Nothing changes the account before the admin has seen the
status, the plan and the SQL of the dry run, and said yes.

**Reference**: `admin/README.md` (the status, what each step creates and needs) · `README.md` § Getting started ·
`uv run dlthub snowflake admin status --help` · `admin/admin.mk` (the variables of each target)

## 1. Check the repository

- The admin works in the root of a clone of the `dlthub-on-snowflake-starter` repository: the `make` targets run
  `admin/` of that repository. When `admin/init.py` is missing, stop and tell the admin that dltHub on Snowflake is in
  Private Preview, available after contacting dltHub.
- If the user is not an admin, stop. Write them the message for their admin from (`setup-snowflake-workspace`),
  step 6.
- `uv` must run: https://docs.astral.sh/uv/getting-started/installation/. The status checks the other tools.

## 2. Pick the admin connection

**Never read `~/.snowflake/connections.toml` or a key file.** `snow connection list` shows the connections with
their passwords, tokens and keys masked.

- Several connections: show their names, accounts and roles, and ask which one is the admin's (`$ARGUMENTS` when
  given). Propose the one whose role is `ACCOUNTADMIN`. One connection: confirm it. Every step uses the same one.
- Without `snow`, ask the admin for the name of the connection: the status says that `snow` is missing.

## 3. Take the status

```sh
make app-status CONNECTION=<admin> [APP=<app>] [ENVIRONMENT="<env> ..."]
```

It reads and changes nothing, in a workspace or outside one. The MCP tool `snowflake_admin_status` returns the same
as data when the dlt workspace MCP server serves the `snowflake` feature. It shows:

- **Local tools**: `snow`, docker and its daemon, and `dlthub-snowflake`, whose version is the tag of the base image.
- **Snowflake connection**: the account, the user, the role and the secondary roles.
- **dltHub apps**: every dltHub app that the role sees, where it came from (a listing or a development install),
  its version and owner. `*` marks the app that the status checks. An account needs one: pass `APP=<name>` to every
  command when it is not `DLTHUB_ON_SNOWPARK_CONTAINER_SERVICES`.
- **App**: the approval of its specification, the environments that it keeps, or why the role cannot read them,
  and the roles that hold its application roles.
- **Environment** blocks: the default environment, those that the app keeps and those named, each with its
  database, shared schema, image repository, base image, compute pool, warehouse and integration: found or not,
  their state and their dltHub markers.
- **Privileges of role**: what each step needs and whether the role holds it. `unknown` means the role may hold it
  through an inherited or a secondary role.
- **Next steps**: the commands to run, with the values that the app keeps.

Show the admin the status as it printed it, not a summary of your own.

## 4. Show the plan and ask

The plan is the **Next steps** of the status, in their order. Then ask the admin for what they need:
- the environments to set up, `prod` first;
- for an environment that the app does not keep: the **database** of its workspace schemas, with no default. It
  must exist: create it only after a yes (`CREATE DATABASE IF NOT EXISTS <database>;`). Then the compute pool, the
  warehouse and the integration: the default names that the status shows, or objects that exist
  (`COMPUTE_POOL=`, `WAREHOUSE=`, `INTEGRATION=`);
- the roles that deploy in each environment.

A rerun of `make app-init` keeps what the app stores, and a value that the admin passes replaces it. The object of the
old name stays, and the workspaces use the new one from their next deploy.

An app from a listing whose version predates the environments cannot keep them: dltHub releases the version on the
listing. Replacing it with an app in development mode deletes the app and its state, and Snowflake no longer upgrades
it from the listing: never propose it as the plan, only say that it exists.

**STOP**: show the plan as an ordered list of commands, each with what it creates or changes. The compute pool and the
warehouse start suspended and bill only while jobs run. Get the answers and a yes.

## 5. Dry run

A dry run writes the SQL without a connection: it does not read what the app keeps. Pass every value from the plan:

```sh
make install-app CONNECTION=<admin> APP=<app> DRY_RUN=1
make app-init CONNECTION=<admin> APP=<app> ENVIRONMENT=prod DATABASE=<database> COMPUTE_POOL=<pool> WAREHOUSE=<warehouse> INTEGRATION=<integration> DRY_RUN=1
make grant-role CONNECTION=<admin> APP=<app> ENVIRONMENT=prod ROLE="<role> ..." DRY_RUN=1
```

Run only those of the plan. Each prints the folder of its SQL. The SQL of `grant-role` names the objects with
placeholders: put in the names from the status when you show it. Show the admin what the statements do. They create
only what is missing (`IF NOT EXISTS`) and change no object that exists.

**STOP**: the steps create account-level objects and grants. Get an explicit yes.

## 6. Run

Run the commands of the dry run without `DRY_RUN=1`, in the order of the plan:
- `make install-app` creates or upgrades the app.
- `make app-init`, once per environment, stores the environment in the app after its objects exist. It builds and
  pushes the base image, which takes some minutes, unless `SKIP_IMAGE=1`, which the status proposes when the image
  is there. Run it again after an upgrade of `dlthub-snowflake`: every version has its own base image.
- `make grant-role`, once per environment. Then the admin grants the role to the users:
  `GRANT ROLE <role> TO USER <user>;`.

When a step fails, its message says what is missing. Get it fixed or switch to a role that has it, then run the
step again.

## 7. Check and hand over

- Take the status of step 3 again and show what changed. Its Next steps say "Nothing to do" when the plan is done.
- In Snowsight, the admin opens the app: its status page shows the organization and the connected workspaces. There
  are none before the first deploy.
- Tell the admin what to send to the users: the role, and the name of the app when it is not the default one. The
  rest comes from the app. The users then run (`setup-snowflake-workspace`), and (`add-environment-to-snowflake`) for
  another environment.
- Tell the admin what the app does today: it works in the Isolated residency level only, so nothing leaves the
  account, and the jobs are batch jobs only (`connect-dlthub-control-plane`).

## Uninstall and wipe

Only when the admin asks for it, after the status of step 3, a dry run (`DRY_RUN=1`) and an explicit yes:

```sh
make uninstall-app CONNECTION=<admin> APP=<app>   # drops the app; the shared objects, the pools and the warehouses stay
make wipe-app CONNECTION=<admin> APP=<app>        # also drops the pools and the warehouses of its environments
```

The wipe asks for the name of the app. It drops a pool or a warehouse only with the dltHub markers of the setup, and
says which ones it leaves before it asks. Both list what they dropped and what they did not find. The workspace
schemas stay: the roles of the users own them.
