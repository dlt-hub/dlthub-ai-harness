# What leaves Snowflake

Read this when you pick a data residency level with the user or the admin, explain what leaves the Snowflake
account, or explain why job runs depend on dltHub.

The **data residency** level decides what leaves the Snowflake account and what dltHub gives back. At every level,
the compute, the data, the code and the logs of the jobs stay in Snowflake, and Snowflake holds the billing events.

**Reference**: [Regions and data residency](https://dlthub.com/docs/hub/platform-capabilities/regions.md)

## The levels

| Level | What leaves Snowflake, and where to | What dltHub gives |
|---|---|---|
| `isolated` (the default) | nothing of the jobs. A linked app checks its key with dltHub at most once a day. The app records the job runs in the account | cron schedules, follow-up jobs, an explicit refresh. No intervals, no freshness checks |
| `control_plane` | the workspace, its jobs, triggers and schedules, its deployment versions, and the job runs with their start, end and status. To the dltHub control plane | orchestration: an interval for each job run, freshness checks, job runs in the dltHub web app, alerts on success and failure, the job DAG |
| `observability` | also the traces and the schemas of the pipeline runs, and the results of the jobs. To the data plane of the organization | pipeline and dataset observability: execution metrics, row counts, exceptions with stack traces, schemas, lineage |

- Each level adds to the one before it. Only metadata leaves, never data, except what the job code puts in a job
  result or an exception message.
- The data plane is in the region of the organization, EU or US.
- The logs of the job services never leave Snowflake, at any level.
- The code, the configs and data access from dltHub (agentic context, dual deployment) are not available on
  Snowflake.

## What dlt sends at `observability`

- After each pipeline run, its trace: the steps and their timing, the row counts, the exceptions with their stack
  traces, the execution context, and the config values that the run resolved. dlt replaces secret values with
  `<secret>`. The trace of the load step holds the user, the account host and the database of the destination,
  never the password.
- After each load step, the pipeline name, the destination, the dataset name and every schema of the pipeline.
- The result that a job declares with `job_result()`: any JSON that the job code returns.

dlt sends them to the **telemetry address** of the job run: an address on the data plane, with a ticket signed for
that job run, so the address is a credential. The app passes it to the container when the job run starts and never
stores or logs it. At `isolated` and `control_plane`, the job service gets no telemetry address, and dlt sends
nothing.

The job services reach the data plane through the data plane integration of the environment, which the admin
creates and grants. **Blocked telemetry is silent**: dlt logs a failed send only at the DEBUG level, and the job run
does not fail.

## Depending on dltHub

- **From `control_plane` up**, each job run starts with a call to dltHub. When dltHub does not answer, the job run
  does not start. At its end, the app records the end in Snowflake first and reports it again later when dltHub
  does not answer. A deploy needs dltHub too: when dltHub does not take the new jobs, the deploy fails, and dltHub
  refuses the job runs of the new tasks until a deploy succeeds.
- **At `isolated`, with a linked app**, the app checks the key of the organization with dltHub at most once a day,
  when a job run starts. When dltHub does not answer, the job run starts. When dltHub refuses the key, job runs stop
  until the admin sets a valid key. An app with no link checks nothing.

## When a level takes effect

The level is `data_residency` in `[snowflake.deploy]`, in the config of the write profile of the environment. The
app stores it with the workspace deployment at the next command that connects the workspace, which every deploy
does, a dry run included. From then on, every job run that starts uses the stored level, also the job runs of jobs
deployed before. So deploy right after the dry run: until the deploy ends, dltHub does not know the jobs, and at
`observability` the job services do not have the data plane integration yet.

A job run keeps the level that it started at, also when its workspace deploys at another level while it runs.

## Who decides what

| Decision | Who |
|---|---|
| the link to a dltHub organization: one organization per app, for good | the admin, with a key of an owner of the organization |
| the maximum level of the app | the admin |
| the level of a workspace in one environment, up to the maximum | the developer, with the user's yes |

- Without a link, the app runs workspaces at `isolated` only. Another organization needs a new install of the app.
- The app refuses a workspace level that is more than the maximum.
- A lower maximum stops the next deploy of every workspace above it, and their job runs stop starting.
- The admin's side is (`admin-link-and-set-data-residency`).

## Where to see it

- **The dltHub web app** ([app.dlthub.com](https://app.dlthub.com)), from `control_plane` up, for the members of
  the linked organization. An owner of the organization invites them:
  [Users and roles](https://dlthub.com/docs/hub/platform-capabilities/users-and-roles.md). Each environment is a
  workspace deployment of its own there, and a job run has the same dltHub Run ID in Snowflake and in dltHub.
- **The status page of the dltHub app**, at every level: in Snowsight, under the apps of the account. It shows the
  linked organization and the workspace deployments, with their job runs and run time. A role with the application
  role `ADMIN` or `WORKSPACE_DEPLOYER` opens it, and Snowsight asks for a warehouse to run it.
