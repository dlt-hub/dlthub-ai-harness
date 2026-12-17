# Roles: who does what

Read this when you choose the roles of an installation, when a role other than `ACCOUNTADMIN` runs the admin
commands or owns the app, or when teams that do not trust each other share one account.

**Reference**:
[GRANT APPLICATION ROLE](https://docs.snowflake.com/en/sql-reference/sql/grant-application-role) ·
[access control privileges](https://docs.snowflake.com/en/user-guide/security-access-control-privileges) ·
[approve app specifications](https://docs.snowflake.com/en/developer-guide/native-apps/ui-consumer-app-spec)

## Who does what

| Who | Does | Owns or holds |
|---|---|---|
| the owner of the app: the role that installed it | upgrades and drops the app, grants its application roles | the app, and every application role of it: `ADMIN`, `WORKSPACE_DEPLOYER`, `JOB_RUNNER` |
| the admin role: the role that the admin commands run as, `ACCOUNTADMIN` by default | sets up the environments, links the dltHub organization, grants the deploying roles | the pools, the warehouses, the environment schemas, the integrations and their network rules |
| `SECURITYADMIN` | in production, reviews the hosts of the app and approves its access to dltHub | `MANAGE APPLICATION SPECIFICATIONS` |
| a deploying role | deploys workspaces and runs their jobs | the workspace schemas with their tasks, secrets and job services, and the data schemas |

## Why the admin commands run as ACCOUNTADMIN

- Snowflake takes the privilege to create an object from the primary role of the session only, never from a
  secondary role. So every admin command, the status too, switches to `ACCOUNTADMIN`, which holds every privilege
  that the commands need.
- Only `ACCOUNTADMIN` can grant `EXECUTE TASK`, and every deploying role needs it. So a command that grants runs as
  `ACCOUNTADMIN`: `admin grant`, and `admin init` with `--deployer-role`.
- The link approves the app's access to dltHub, which needs `MANAGE APPLICATION SPECIFICATIONS`. `ACCOUNTADMIN` and
  `SECURITYADMIN` hold it by default. The owner of an app does not get it by owning the app.
- `--run-as-role <role>` runs a command as another role of the user. The status with the same option lists what
  that role lacks for each step. It checks only the direct grants of the role: a privilege that the role gets
  through another role shows as unknown.
- A user without `ACCOUNTADMIN` can run `admin init` without `--deployer-role`, with `--run-as-role`. A user with
  `ACCOUNTADMIN` then runs `admin grant`.

## An app owned by another role

The role that installs the app owns it. Only the owner, or a role that holds an application role
`WITH GRANT OPTION`, grants the application roles. `MANAGE GRANTS` does not apply to them, so `ACCOUNTADMIN` cannot
grant them for an app that another role owns.

In production, a dedicated role owns the app, for example `DLTHUB_ADMIN`, not `ACCOUNTADMIN`. That role installs the
app: it needs `IMPORT SHARE` and `CREATE APPLICATION` on the account. Then the owner gives the role that runs the
admin commands what they need:

```sql
GRANT APPLICATION ROLE <app>.ADMIN TO ROLE <admin role>;   -- the settings, the key, the tag of the pool and warehouse
GRANT APPLICATION ROLE <app>.WORKSPACE_DEPLOYER TO ROLE <admin role> WITH GRANT OPTION;
GRANT APPLICATION ROLE <app>.JOB_RUNNER TO ROLE <admin role> WITH GRANT OPTION;   -- admin grant passes both on
```

The owner can also run the setup itself, with `--run-as-role <owner>`: then it owns the objects of the
environments, and only `admin grant` runs as `ACCOUNTADMIN`, after the two grants `WITH GRANT OPTION` to it.

## Choosing the deploying roles

- **A job is as powerful as its deploying role.** Snowflake runs a task with the privileges of the role that owns
  it, and the job service connects as that role. The code of a job, and every package in its image, can do what
  the role can do. So a deploying role is never `ACCOUNTADMIN` or another admin role.
- A role of its own per environment keeps the `ci` jobs away from the `prod` data.
- The roles of production, and what each grant allows: `grants.md` of (`admin-add-environment-and-grants`).

## Several apps in one account

The app does not separate the workspaces of the roles that share it: they trust each other (`grants.md` of
(`admin-add-environment-and-grants`)). Teams that do not trust each other get one app each: one app per trust zone.

- Install each app from the listing under its own name, `DLTHUB_ON_SNOWPARK_CONTAINER_SERVICES_<SUFFIX>`, and pass
  `--app <name>` to every admin command.
- Each workspace names its app with `dlthub_app` under `[snowflake.deploy]`.
- Each app has its own environments, its own maximum data residency and its own dltHub organization. The objects of
  its environments get its suffix ([environment.md](environment.md)).
