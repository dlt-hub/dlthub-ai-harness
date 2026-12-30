# Uninstall and wipe

Read this when the admin asks to remove the dltHub app (uninstall), or the app and the objects of its environments
(wipe), or to link another dltHub organization. Never propose it as a fix.

**Reference**:
[Uninstall a Native App](https://docs.snowflake.com/en/developer-guide/native-apps/consumer-guide-uninstall) ·
[DROP APPLICATION](https://docs.snowflake.com/en/sql-reference/sql/drop-application) ·
[DROP COMPUTE POOL](https://docs.snowflake.com/en/sql-reference/sql/drop-compute-pool)

## What goes and what stays

| Goes with the app | Stays, owned by |
|---|---|
| the job runs, the workspace deployments, the settings of the environments | the compute pools, the warehouses, the environment schemas with their image repositories and network rules, the environment and data plane integrations: the admin role |
| the key and the link of the dltHub organization, the maximum data residency | the workspace schemas with their Snowflake tasks, secrets and procedures: the deploying roles |
| the app's own integration `<app>_EAI` | the data schemas of the jobs: the deploying roles |
| the application roles, and every grant of them | the event table: it belongs to the account |
| the tag of the app: the pools and the warehouses lose this marker | the database: the setup did not create it |

## Before you drop anything

1. Take the status and keep it: it names the objects, the database and the roles of every environment. After the
   drop, no command can read them from the app.
2. Ask the developers to pause their jobs with (`maintain-snowflake-jobs`). Their Snowflake tasks keep their
   schedules, and every job run fails without the app.
3. **STOP**: show the statements below with the names from the status, and what goes and what stays. Snowflake
   cannot restore a dropped app. Get an explicit yes.

## Uninstall: drop the app

As the owner of the app:

```sql
DROP APPLICATION <app> CASCADE;   -- CASCADE also drops the objects that the app owns outside itself
```

## Wipe: also drop the objects of the environments

Drop only the objects that the setup created: the objects of the default names. Ask the admin which names they
passed with `--compute-pool`, `--warehouse`, `--integration` or `--image-repository`. These objects existed before
the setup or serve other work, so they stay. The status cannot tell them apart: the setup marks every pool and
warehouse that it uses, and an integration that the admin named looks like any other.

As the admin role, which owns the objects, for each environment of the status:

```sql
ALTER COMPUTE POOL <pool> STOP ALL;    -- a pool with running services does not drop. This drops them
DROP COMPUTE POOL <pool>;
DROP WAREHOUSE <warehouse>;
DROP IMAGE REPOSITORY <database>.DLTHUB_ENV_<ENV>.IMAGES;   -- with the base image and every workspace image
DROP EXTERNAL ACCESS INTEGRATION DLTHUB_<ENV>_ACCESS;
DROP EXTERNAL ACCESS INTEGRATION DLTHUB_<ENV>_DATAPLANE;
DROP SCHEMA <database>.DLTHUB_ENV_<ENV>;   -- with the network rules EGRESS and DATAPLANE
```

- An app with a suffix has it in every name ([environment.md](environment.md)).
- Snowflake cannot restore the images of a dropped repository: a new setup builds the base image again, and every
  workspace deploys its image again.
- The workspace schemas and the data schemas stay: their deploying roles own them and drop them.

## Install again, or link another organization

A new install from the listing starts empty. An app links one dltHub organization for good, so another
organization needs exactly this: uninstall, then install again. Then, with the databases and the object names from
the status that you kept:
1. set up the app and `prod` with (`admin-init-context-runner`). It links the organization in the same run when the
   key is in the app first. The objects that stayed are used again, and the setup marks the pool and the warehouse
   with the tag of the new app;
2. set up each other environment and grant its roles with (`admin-add-environment-and-grants`);
3. the developers deploy every workspace again: the new app knows no workspace deployment.
