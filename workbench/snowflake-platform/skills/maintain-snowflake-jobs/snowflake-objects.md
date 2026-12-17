# What deploy creates in Snowflake

Read this when the `dlthub snowflake` commands do not explain a failure, or when the user asks what is in the
workspace schema and who can read it. The SQL runs as the deploying role: it owns the workspace schema and everything
in it.

**Reference**: [TASK_HISTORY](https://docs.snowflake.com/en/sql-reference/functions/task_history) ·
[Service logs](https://docs.snowflake.com/en/developer-guide/snowpark-container-services/monitoring-services)

## The workspace schema and its objects

One schema per workspace deployment, `<database>.DLTHUB_<WORKSPACE DEPLOYMENT>`. The examples use
`ANALYTICS.DLTHUB_GITHUB_ACTIONS` and the job `github_pipeline.load_github_actions`.

| Object | Name | What it does |
|---|---|---|
| Snowflake task | one per batch job, named after its job ref: `GITHUB_PIPELINE_LOAD_GITHUB_ACTIONS` | its schedule, config, overlap policy and timeout. It calls `DLTHUB_RUN_JOB` |
| procedure | `DLTHUB_RUN_JOB` | starts the job service of a job run and closes the job run in the app |
| procedure | `DLTHUB_DISPATCH` | starts the follow-up Snowflake tasks after a job run closes |
| job service | `<task name>_<uuid>`, one per job run | runs the workspace image. It is gone after the job run, and its logs stay in the event table |
| stage | `DEPLOYMENTS` | the specifications of the job services |
| secrets | one per secrets file of the environment | the values of the secrets files |
| function | `DLTHUB_SECRET` | returns a secrets file to the job in its own session |
| network rule and integration | `EGRESS`, and `<DATABASE>_<WORKSPACE SCHEMA>_EGRESS_<hash>` | only with `egress_hosts`: the hosts of the workspace |

The tag `DLTHUB_ENVIRONMENT` names the environment on the schema, its Snowflake tasks and its job services. The
workspace images are in the image repository of the environment, not in this schema. The datasets that dlt loads
are schemas of their own.

## Who owns and reads what

- **The deploying role owns all of it**, and every job runs as that role. So a job can read the secrets of every
  workspace schema of its role, change its tasks and start job runs.
- **A secret** is readable by the deploying role, every role that inherits it, and every role with `USAGE` on
  `DLTHUB_SECRET`. Deploy grants it to nobody.
- **A role with `OPERATE` on a task** can start a job run, also with a refresh that drops and reloads the tables of
  the job. The job run has the rights of the owner.
- **The logs** are in the event table of the account: roles with `SELECT` on it read the lines of every job. The
  owner of a job service reads its own lines without that grant.
- **The task history** holds the answer of `DLTHUB_RUN_JOB` for each run: the owner of the task and roles with
  `MONITOR EXECUTION` read it.
- **The query history** holds the text of each statement, with the job inputs. Deploy binds the values of the
  secrets, so they are not in the text.
- **The job runs in the app** are readable by every role that holds the application roles of the app, for every
  workspace of the app.

## Diagnosing below the commands

```sql
SHOW TASKS IN SCHEMA ANALYTICS.DLTHUB_GITHUB_ACTIONS;

-- the task runs of the last 24 hours, with their errors
SELECT name, state, error_message, query_id, scheduled_time
FROM TABLE(ANALYTICS.INFORMATION_SCHEMA.TASK_HISTORY(
  SCHEDULED_TIME_RANGE_START => DATEADD('hour', -24, CURRENT_TIMESTAMP()),
  TASK_NAME => 'GITHUB_PIPELINE_LOAD_GITHUB_ACTIONS'));
```

- `state` `SUSPENDED` in `SHOW TASKS`: a paused job, a job with no schedule (a manual or follow-up job), an archived
  job, or a task that Snowflake suspended after 10 failed runs in a row. `job list` marks the archived jobs and the
  jobs without a schedule.
- A task run that failed with no job run in the app: the container failed before the runner registered the job run.
  The `error_message` of the task run has the reason. The run procedure also logs the error of a failed job service
  to the event table, when the admin set `LOG_LEVEL = ERROR` on the database (`environment.md` of
  (`admin-init-context-runner`)).
- `SKIPPED` in the task history: the previous job run was still running, and the job allows no overlap
  (`execute.concurrency`).

```sql
-- while the job service runs: the last lines of the runner container
SELECT SYSTEM$GET_SERVICE_LOGS(
  'ANALYTICS.DLTHUB_GITHUB_ACTIONS.GITHUB_PIPELINE_LOAD_GITHUB_ACTIONS_<uuid>', '0', 'runner', 500);

-- after it ends: the log history of the service from the event table
SELECT TIMESTAMP, LOG
FROM TABLE(ANALYTICS.DLTHUB_GITHUB_ACTIONS.GITHUB_PIPELINE_LOAD_GITHUB_ACTIONS_<uuid>!SPCS_GET_LOGS())
WHERE CONTAINER_NAME = 'runner'
ORDER BY TIMESTAMP;
```

`job-runs info <run id>` prints the name of the job service. The log history needs an event table on the account
(`SHOW PARAMETERS LIKE 'EVENT_TABLE' IN ACCOUNT`). Without one, no log line is left after the job service is gone:
the dltHub app keeps none.

## Rules

- Change Snowflake tasks only with the `dlthub snowflake` commands and deploy. A hand edit is overwritten, or the
  task no longer matches its record.
- Never drop the workspace schema or its objects without the user's explicit yes: the job runs and the schedules go
  with them.
