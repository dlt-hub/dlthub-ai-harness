---
name: admin-init-context-runner
description: "Use when an admin installs, checks or removes the SPCS Context Runner in a Snowflake account: the dltHub app from its listing, admin status, admin init, what the setup creates for a security review, an admin init that fails, a dlthub snowflake command that says an admin must set up the app, uninstall or wipe, for the app with its default environment prod and its roles. Not for more environments or roles (admin-add-environment-and-grants)."
argument-hint: "[admin-connection] [database] [deployer-role]"
---

# Set up the SPCS Context Runner in a Snowflake account

An account admin installs the dltHub app once per account, then sets it up with its default environment `prod`, at
the data residency `isolated` or, in the same run, linked to the dltHub organization. At the end, the developers
deploy with the role that the setup granted.

**Reference**:
[Install an app from a listing](https://docs.snowflake.com/en/developer-guide/native-apps/ui-consumer-installing) ·
[roles.md](roles.md) (who does what, why `ACCOUNTADMIN`, several apps) · [environment.md](environment.md) (what the
setup creates, sharing, cost) · [uninstall.md](uninstall.md) · `uv run dlthub snowflake admin <command> --help`

Parse `$ARGUMENTS`: `admin-connection` (optional), the Snowflake connection of the admin. `database` (optional), the
database of the workspace schemas. `deployer-role` (optional), the role that the developers deploy with.

## Blockers

- **Check, show, then change.** Nothing changes the account before the admin has seen the status, the plan and the
  SQL of the dry run, and said yes.
- **Never read `~/.snowflake/connections.toml` or a key file.** `snow connection list` masks passwords and keys.
- **The user must be the admin.** A developer gets the message for their admin from (`setup-snowflake-workspace`).
- **Never ask for the dltHub key.** The admin puts it into the app in Snowsight.
- **Uninstall or wipe only when the admin asks**, after the status and an explicit yes: [uninstall.md](uninstall.md).

## 1. Check the tools and pick the connection

```sh
uv pip show dlthub-snowflake      # the admin commands come with it
docker buildx version             # the setup builds the base image: buildx 0.26 or newer
snow connection list              # the connections, with their accounts, users and roles
```

- Run the commands in a uv project that depends on `dlthub-snowflake`, for example the developers' workspace. Without
  it, tell the admin that dltHub on Snowflake is in Private Preview, available after contacting dltHub, and stop.
- No docker or no buildx: `--skip-image` sets up the rest. `admin environment add <env>` on a machine with docker
  pushes the base image later.
- Ask which connection is the admin's (`$ARGUMENTS` when given), and propose one whose user holds `ACCOUNTADMIN`.
  Without `snow`, ask for its name. The commands run as `ACCOUNTADMIN` whatever the role of the connection. A user
  without it needs `--run-as-role <role>` ([roles.md](roles.md)).
- Each command opens one connection, and its status uses the same one. With a sign-on in a browser, prefer one
  `admin init` to several commands.

## 2. Take the status

```sh
uv run dlthub snowflake admin status --connection <admin> [--app <app>]   # reads, changes nothing
```

Show the admin the status as it printed it, not a summary. Its Next steps are the plan, in their order:
- no dltHub app: step 3;
- the core version is out of range: (`admin-upgrade-context-runner`) first;
- `prod` is set up in the app already: the setup is done. More environments and roles are
  (`admin-add-environment-and-grants`).

## 3. Install the app from its listing

Only when the status sees no app. You cannot install it: the admin does, in Snowsight, as a role with
`IMPORT SHARE` and `CREATE APPLICATION` (`ACCOUNTADMIN` has both):
1. open the dltHub listing in Snowflake Marketplace and select **Get**;
2. pick the warehouse of the install. Keep the **Application name** `DLTHUB_ON_SNOWPARK_CONTAINER_SERVICES`, or pass
   the other name with `--app` to every command;
3. select **Get**, then take the status again.

The role that installs the app owns it, and only the owner grants its application roles. A dedicated owner role:
[roles.md](roles.md). The app installs `dlthub-client` from Snowflake's PyPI repository, through the database role
`SNOWFLAKE.PYPI_REPOSITORY_USER`, which Snowflake grants to `PUBLIC`. An account that revoked it grants it back
([third-party packages](https://docs.snowflake.com/en/developer-guide/udf/python/udf-python-packages)):

```sql
GRANT DATABASE ROLE SNOWFLAKE.PYPI_REPOSITORY_USER TO ROLE PUBLIC;
```

## 4. Plan the setup

Ask the admin for:
- **the database** of the workspace schemas. It also holds the environment schema `DLTHUB_ENV_PROD`. It has no
  default and must exist: create it only after a yes (`CREATE DATABASE <database>;`);
- **the objects**: the default names that the status shows, or objects that exist (`--compute-pool`,
  `--warehouse`, `--integration`, `--image-repository`). What stays as it is and what the setup changes:
  [environment.md](environment.md);
- **the roles that deploy**, one `--deployer-role` each. The jobs run as this role, so it is the role of the
  developers, not `ACCOUNTADMIN` ([roles.md](roles.md));
- **the maximum data residency**. `isolated` keeps everything in the account, and the link can come later with
  (`admin-link-and-set-data-residency`). When the admin wants dltHub orchestration or observability from the start,
  use one command: an owner of the dltHub organization creates the key, and the admin puts it into the app in
  Snowsight right after the install (steps 3 and 4 of (`admin-link-and-set-data-residency`)). Then
  `admin init --data-residency control_plane` or `observability` links the organization, sets up `prod` with its
  data plane integration and grants it, in one run. Get an explicit yes for the level.

**STOP**: show the plan: the command with every value, and what it creates ([environment.md](environment.md)). The
compute pool and the warehouse start suspended and bill only while jobs run. Get the answers and a yes.

## 5. Dry run

```sh
# writes the SQL to a temporary folder: no connection, no change
uv run dlthub snowflake admin init --connection <admin> [--app <app>] --database <database> \
  --data-residency <level> --deployer-role <role> [--deployer-role <role>] --dry-run
```

The dry run reads nothing, so the grants name the objects with placeholders: put in the names from the status when
you show them. Show the admin what the statements do. They create only what is missing.

**STOP**: the command creates account objects and grants. Get an explicit yes.

## 6. Run admin init

Run the command of step 5 without `--dry-run`. On one connection, it stops at the first step that fails:
1. above `isolated`, approves the app's access to dltHub and links the organization of the key in the app;
2. creates the objects of `prod`, stores its settings in the app and sets the maximum data residency;
3. builds and pushes the base image `dlthub-base:<version>`: some minutes;
4. grants the objects and the application roles to every `--deployer-role`;
5. prints the status.

A failed step prints what is missing and the SQL that fixes it, with who runs it. Show it to the admin and get a
yes. After the fix, run the same command again: it keeps what exists.

## 7. Check and hand over

- Take the status: done when its Next steps propose nothing more for `prod`.
- Propose `LOG_LEVEL` on the database: without it, the error of a failed job service does not reach the event table
  ([environment.md](environment.md)).
- The admin grants the role to the developers: `GRANT ROLE <role> TO USER <user>;`.
- The admin sends the developers the role, the environment `prod`, the maximum data residency, and the name of the
  app when it is not the default one. The rest comes from the app.

## Handovers

- The developers set up their workspace and deploy → (`setup-snowflake-workspace`), then
  (`deploy-snowflake-workspace`).
- The link to dltHub later, or a new maximum → (`admin-link-and-set-data-residency`).
- Another environment, another role, or an integration that a developer asks for →
  (`admin-add-environment-and-grants`).
- A new release, or a status that says to upgrade → (`admin-upgrade-context-runner`).
- Remove the app → [uninstall.md](uninstall.md).
