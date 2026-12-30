# Environments and what their setup creates

Read this when you plan an environment, choose between new objects and objects that exist, change an environment
later, or explain to a security review or a budget owner what the setup creates and what it costs.

## What an environment is

An **environment**, for example `prod`, `ci` or `staging`, is what a workspace deploys to. Every `dlthub snowflake`
command takes `--environment`, and `prod` is the default. `admin init` sets up `prod`, and
`admin environment add <env>` each other one. The app stores the settings of each environment: its database and
the names of its objects. Every command of the developers reads them from the app.

A small team often needs only `prod`, and maybe `ci`. A company with sensitive data adds `dev`, `ci`, `staging` and
`prod`, and gives `prod` its own role, database, warehouse, image repository and egress.

## What the setup creates and who owns it

| Object | Default name | Holds or does |
|---|---|---|
| environment schema | `<database>.DLTHUB_ENV_<ENV>` | the image repository and the network rules of the environment |
| image repository | `IMAGES` in the environment schema | the base image `dlthub-base:<version>` and the workspace images |
| compute pool | `DLTHUB_<ENV>_POOL` | runs the job services |
| warehouse | `DLTHUB_<ENV>_WH` | runs the Snowflake tasks, the procedures and the queries of the job services |
| environment integration | `DLTHUB_<ENV>_ACCESS`, rule `EGRESS` | the egress of every job service: every host on port 443, every secret |
| data plane integration | `DLTHUB_<ENV>_DATAPLANE`, rule `DATAPLANE` | only when the app links the dltHub organization: the data plane host |

The role that the admin commands run as, `ACCOUNTADMIN` by default, owns these objects ([roles.md](roles.md)). The
egress of the jobs and how to limit it: `integrations.md` of (`admin-add-environment-and-grants`). The app has no
compute of its own: its procedures run on the warehouse of the caller, and it keeps only the names of the objects.
Deploy creates the workspace schemas later, one per workspace deployment, in the database of the environment, or in
the `database` that a workspace sets under `[snowflake.deploy]`. The deploying role owns them.

## Environments and apps share nothing

By default, each environment gets its own image repository, integrations, compute pool and warehouse. So `prod` can
run in another database and as another role than `ci`. Several apps in one account share nothing either: an app
named `DLTHUB_ON_SNOWPARK_CONTAINER_SERVICES_<SUFFIX>` puts `_<SUFFIX>` at the end of every name. In the app
`DLTHUB_ON_SNOWPARK_CONTAINER_SERVICES_FINANCE`, `prod` gets `DLTHUB_PROD_POOL_FINANCE` and
`DLTHUB_ENV_PROD_FINANCE.IMAGES`. An app of another name, for example `MY_APP`, gets its whole name as the suffix. A
name given as an option wins.

What to share, and when:
- **a database**: environments may share one. In production, give each environment its own database: a deploying
  role can create any schema in the database of its environment.
- **a warehouse or a pool**: every role on a shared warehouse sees the queries of the others, and every role on a
  shared pool can run any service in it. Share them only inside one trust zone.
- **the image repository**: every deploying role of the environment pulls every image and can push any tag. In
  production, it holds only the base image, and each workspace pushes to a repository of its own
  (`workspace-image.md` of (`deploy-snowflake-workspace`)).

What each grant allows in detail: `grants.md` of (`admin-add-environment-and-grants`).

## Objects that exist

- The setup creates an object only when it is missing. So `--compute-pool`, `--warehouse`, `--integration` and
  `--image-repository` can name objects that exist.
- A pool or a warehouse that exists keeps its size and settings. The setup sets the dltHub comment and the tag of
  the app on it. Deploy and the runner run jobs only on a pool and a warehouse with both markers. The markers keep
  the jobs on the compute that the admin gave them. They are no access control: a workspace can turn the check off.
- An integration that exists stays as it is, also one named with `--integration`, and gets no rule. The commands do
  not check what it allows. When it allows no secret, a workspace with secrets needs a `workspace_integration` that
  allows them.
- A network rule `EGRESS` that exists keeps its hosts.
- The database must exist: the setup creates none. A role with `CREATE DATABASE` creates it, after a yes.

## Changing an environment later

- Run `admin environment add <env>` again with the option. The app keeps the other settings, so the run needs no
  `--database` and keeps the maximum data residency.
- The object of the old name stays. The workspaces use the new one from their next deploy. Drop the old one by name
  when nothing uses it.
- `admin grant` names the objects of the environment: run it again for every role that deploys there.
- The run pushes the base image of the local `dlthub-snowflake` version, unless `--skip-image`. Each version has its
  own base image (`versions.md` of (`admin-upgrade-context-runner`)).

## Cost and its limits

- The pool is `CPU_X64_XS`, with 1 to 10 nodes. A node above the first starts only while jobs wait for room.
  `MAX_NODES = 10` is the hard limit of its cost. It suspends after 300 s without a job service.
- The warehouse is `XSMALL` and suspends after 60 s.
- Both start suspended and bill only while they run.
- A job that needs more memory or CPU than the default instance family gives needs a pool of another family
  (`job-instance.md` of (`deploy-snowflake-workspace`)).

Nothing else limits the cost: no resource monitor, no budget, no alert when a task fails, and the statement timeout
of a warehouse is 2 days by default. In production, add a resource monitor and a statement timeout to each warehouse
of the jobs, a budget on the pool, and a task alert for the people on call.

## The errors of failed job services

The run procedure of a job logs the error of a failed job service to the event table of the account, as an `ERROR`
message. Snowflake ingests it only when the `LOG_LEVEL` is `ERROR` or lower, and the default is `OFF`. The status
does not check it. Set it once for the database of each environment, and for each database that a workspace sets,
with `MODIFY LOG LEVEL` on the account and `MODIFY` on the database:

```sql
ALTER DATABASE <database> SET LOG_LEVEL = ERROR;
```

The app also records the error with the job run. The event table keeps it when the app cannot record it.
`SHOW PARAMETERS LIKE 'EVENT_TABLE' IN ACCOUNT;` names the event table. A role reads the default one,
`SNOWFLAKE.TELEMETRY.EVENTS`, with the application role `SNOWFLAKE.EVENTS_ADMIN`. How to read the logs of a job:
`snowflake-objects.md` of (`maintain-snowflake-jobs`).
