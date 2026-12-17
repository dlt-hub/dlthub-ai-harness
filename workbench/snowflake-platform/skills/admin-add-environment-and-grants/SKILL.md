---
name: admin-add-environment-and-grants
description: "Use when an admin sets up another environment of the dltHub app in Snowflake or gives a role access: admin environment add, admin grant, a team or role that must deploy, a user who needs the role, deploy says an environment is not set up in the dltHub app, an external access integration that a developer asks for, for the environments, roles and egress of the SPCS Context Runner. Not for a workspace's own environment (add-environment-to-snowflake)."
argument-hint: "[environment] [role]"
---

# Add an environment or a role to the SPCS Context Runner

An admin sets up each environment besides `prod` once, gives every role that deploys there access, and grants the
role to its users. A developer who needs egress that the environment does not allow gets an integration from the
admin. At the end, the developers of each role deploy to the environment.

**Reference**: [grants.md](grants.md) (what a grant allows, when to grant again, production roles) ·
[integrations.md](integrations.md) (the egress of a job service, an integration by hand) · `environment.md` and
`roles.md` of (`admin-init-context-runner`) · [GRANT ROLE](https://docs.snowflake.com/en/sql-reference/sql/grant-role)

Parse `$ARGUMENTS`: `environment` (optional), for example `ci` or `staging`. `role` (optional), the role that
deploys there.

## Blockers

- **The app is set up.** The status shows the default environment set up in the app. Else
  (`admin-init-context-runner`) first.
- **Check, show, then change.** Nothing changes the account before the admin has seen the status, the plan and the
  SQL of the dry run, and said yes.
- **The deploying role is not `ACCOUNTADMIN`.** The jobs run as the role that deploys them.
- **Above `isolated`, an environment needs the link.** `admin environment add` refuses an app that links no dltHub
  organization at `control_plane` or `observability`: (`admin-link-and-set-data-residency`) first.

## 1. Take the status

```sh
uv run dlthub snowflake admin status --connection <admin> [--app <app>] <env>   # name the new environment
```

- The environment is not set up in the app: steps 2 to 6.
- It is set up: only a role or a user is missing. Go to step 5.
- The status lists the roles that hold the application roles of the app. It does not show which of them hold the
  grants of this environment: ask the admin which roles deploy there.

## 2. Plan

Ask the admin for:
- **the environment name**, as the workspaces name it, for example `ci`;
- **its database**. It must exist, and environments may share one;
- **its objects**: the default names that the status shows, or objects that exist (`environment.md` of
  (`admin-init-context-runner`));
- **the roles that deploy there**. A role of its own per environment keeps the `ci` jobs away from the `prod` data;
- **the users** of each role.

**STOP**: show the plan as an ordered list of commands, each with what it creates or grants. Get a yes.

## 3. Dry run

```sh
# both write their SQL to a temporary folder: no connection, no change
uv run dlthub snowflake admin environment add <env> --connection <admin> [--app <app>] --database <database> \
  --data-residency <maximum> --dry-run
uv run dlthub snowflake admin grant <env> --connection <admin> [--app <app>] --deployer-role <role> --dry-run
```

A dry run reads nothing from the app: pass the maximum data residency that the status shows, which the run keeps.
The grant names the objects with placeholders: put in the names from the status when you show it. What each grant
allows: [grants.md](grants.md).

**STOP**: the commands create account objects and grants. Get an explicit yes.

## 4. Set up the environment

```sh
uv run dlthub snowflake admin environment add <env> --connection <admin> [--app <app>] --database <database> --status
```

It builds and pushes the base image, some minutes, unless `--skip-image`. A linked app also gives the environment
its data plane integration. To change an object later, run it again with the option (`environment.md` of
(`admin-init-context-runner`)).

## 5. Grant the roles

```sh
uv run dlthub snowflake admin grant <env> --connection <admin> [--app <app>] \
  --deployer-role <role> [--deployer-role <role>]
```

Run it as `ACCOUNTADMIN`, the default role of the admin commands ([grants.md](grants.md)). A failed step prints
what is missing and the SQL that fixes it, with who runs it. Run it again whenever the environment gets new objects.

## 6. Grant the role to its users

```sql
GRANT ROLE <role> TO USER <user>;   -- once per user, as a role that can grant the role
```

**STOP**: show the statements and get a yes. Then the admin runs them, or you run them on the admin connection.

## 7. Create an integration that a developer asks for

Only when a developer needs egress that the environment does not give: another port than 443, a host that a
narrowed environment integration leaves out, secrets through a `workspace_integration`, or a deploy that printed
the SQL of an integration for an admin. Ask for the hosts, the ports and the secrets.
[integrations.md](integrations.md) has the SQL, the privileges and who controls the hosts.

**STOP**: show the SQL and get an explicit yes. Then tell the developer the name of the integration.

## 8. Check and hand over

- Take the status: the environment is set up in the app, and its Next steps propose nothing more for it. The status
  does not prove the grants of a role in the environment ([grants.md](grants.md)). When in doubt, run step 5 again.
- Tell the developers the environment, the role, and the name of the app when it is not the default one. The rest
  comes from the app.

## Handovers

- The developers deploy to the new environment → (`add-environment-to-snowflake`).
- A developer uses the new integration → (`deploy-snowflake-workspace`).
- dltHub orchestration or observability in the environment → (`admin-link-and-set-data-residency`).
