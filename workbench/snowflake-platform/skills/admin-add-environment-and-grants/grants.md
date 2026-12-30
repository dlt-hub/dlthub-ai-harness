# What admin grant gives a role

Read this when you show the admin what `admin grant` changes, when you decide which roles share an app or an
environment, or when you set up the roles of production.

`admin grant <env> --deployer-role <role>` reads the objects of the environment from the app and grants them to the
role. Its dry run writes the statements. Who may grant, and why the command runs as `ACCOUNTADMIN`: `roles.md` of
(`admin-init-context-runner`).

## The grants and what else they allow

Each grant has a purpose, and most allow more than the purpose.

| Grant | Purpose | What else it allows |
|---|---|---|
| application role `WORKSPACE_DEPLOYER` | connect a local workspace to its workspace deployment, open the status page of the app | connect to any workspace deployment of the app by its name. The status page lists every workspace |
| application role `JOB_RUNNER` | register and close job runs, read their history | the same for the job runs of every other workspace of the app |
| `USAGE`, `CREATE SCHEMA` on the database | deploy creates the workspace schema, dlt the data schemas | create any schema in that database |
| `EXECUTE TASK` on the account | run the Snowflake tasks that the role owns | |
| `USAGE`, `MONITOR` on the pool | run the job services | create any service in the pool, not only dltHub jobs |
| `USAGE`, `MONITOR` on the warehouse | run the tasks and the queries of the jobs | see the queries of every role on that warehouse, with their bind values: the arguments of their calls to the app |
| `USAGE` on the environment integration | egress and secrets of the job services | reach every host that the integration allows, from any job service or function of the role |
| `USAGE` on the data plane integration, when the environment has one | the traces of the job services at `observability` | reach the data plane host from any job service of the role, at any level |
| `USAGE` on the environment schema, `READ`, `WRITE` on `IMAGES` | pull the base image, push the workspace image | pull every image of the environment, and push any tag: replace the image of another workspace, or the base image of later deploys |

## Roles that share an app trust each other

A procedure of the app cannot see the role that calls it, so the app does not separate workspaces. Every role with
the application roles of one app can connect to, register, close, cancel and read the job runs of every workspace
of that app. Roles that share an app are one trust zone. Teams that do not trust each other get one app each
(`roles.md` of (`admin-init-context-runner`)).

## When to grant again

The status proposes a grant only while no role but the owner holds `WORKSPACE_DEPLOYER`. It does not check what a
role holds in an environment: after the first grant, it never shows a missing one. So run `admin grant` again for
every role that deploys in the environment:
- after the first `admin connect`: the data plane integrations are new;
- after a setup that named other objects for the environment: the grant takes the names from the app;
- for a new role, and for a role in an environment where it did not deploy before.

A grant that the role holds already changes nothing. A deploy of the role finds a missing grant on the pool, the
warehouse or an integration, and stops with the SQL for an admin.

## What a role does not get

- `CREATE INTEGRATION`. A role needs it only when deploy creates the integration of `egress_hosts`. With it, the role
  can create an integration to any host. Without it, deploy prints the SQL for an admin
  ([integrations.md](integrations.md)).
- Deploy grants nothing. It checks the objects of the environment and stops with the SQL for an admin when one is
  missing.

## Production roles

The grants above fit one team that trusts every deploying role and every job. For production:
- **One role per workspace and environment**, held by a service user of CI with a key pair, not by a person
  (`another-role.md` of (`setup-snowflake-data-connection`)). Whoever can change the code that CI deploys has the
  rights of the role: protect that branch as you protect the role.
- **Images.** The repository of the environment holds only the base image, and the role reads it. Each workspace
  pushes to a repository in its own workspace schema. Take back the write access after every grant:
  `REVOKE WRITE ON IMAGE REPOSITORY <database>.DLTHUB_ENV_<ENV>.IMAGES FROM ROLE <role>;`.
- **Warehouse.** One warehouse per trust zone, or no `MONITOR` on a shared one.
- **No `CREATE INTEGRATION`.** The admin creates every integration and owns its network rule.
- **Operator roles** for the people on call: `MONITOR` on the tasks and the job services. `OPERATE` on a task lets a
  role start a job run with `refresh`, which drops and reloads the tables of the job. Give it only to people who may
  do that.
- **Reader roles**: `SELECT` on the data schemas.
