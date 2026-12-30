# How a job run runs and ends

Read this when you explain why a job run ended as it did, why a follow-up did or did not start, what pause, cancel
and a timeout do on Snowflake, or what a job run costs.

## From the Snowflake task to the job service

1. The Snowflake task of a job starts: on its schedule, from `run` or `trigger`, or as a follow-up.
2. The task calls the run procedure of the workspace schema. It starts one job service and waits until the container
   exits.
3. In the container, the runner registers the job run with the dltHub app, and from `control_plane` up the app
   registers it with dltHub. Then the job runs.
4. The run procedure closes the job run in the app, whatever happened in the container, and starts the follow-ups.

The ids of a job run:
- **dltHub Run ID**: the job run in the app, and in dltHub from `control_plane` up. `job-runs` and `logs` take it.
- **Snowflake task run**: the run of the task in the task history.
- **Job service**: named after the task, with a UUID. The number that Snowsight shows for it is visible only to the
  role that owns it, for 30 days.

## End states and follow-ups

| Case | Job run | Follow-ups | Snowflake task run |
|---|---|---|---|
| the job ends with exit code 0 | `completed` | `job.success` | succeeds |
| the job ends with another exit code | `failed`, with the error | `job.fail` | fails |
| the job run is cancelled | `cancelled` | none | succeeds |
| the job reaches its timeout | `cancelled`, at the maximum run time | none | succeeds |
| dltHub declines the job run, from `control_plane` up | `skipped`, with the reason | none | succeeds |
| the container fails before the runner registers a job run | none in the app | `job.fail` | fails |
| the job service still runs well after its timeout | `failed`, and the job service is cancelled | `job.fail` | fails |
| the Snowflake task run is stopped in Snowflake | expires in the app as `cancelled`. The job service goes on until the timeout of its job | none | fails or is cancelled |

No job run in the app, and the Snowflake task run failed: the task history has the reason
([snowflake-objects.md](snowflake-objects.md)).

## Pause

- **In Snowflake**: `job pause` suspends the Snowflake task of the job. A job run in progress goes on. Manual job
  runs (`run`, `trigger`) and follow-ups still start a paused job, as on the dltHub runtime.
- **By Snowflake itself**: after 10 failed task runs in a row (Snowflake's default), Snowflake suspends the
  task. The job shows as paused, though nobody paused it. Fix the cause, then `job resume`.
- **In dltHub**, from `control_plane` up: someone paused the job in the dltHub web app. Its job runs start in
  Snowflake and end as `skipped`.
- A paused job stays paused after a deploy, also when its schedule changed. Deploy never pauses a deployed job.
- A job that takes its interval from its Snowflake task (`dlthub_snowflake.current.task_interval()`) covers the
  paused time in its first scheduled job run after `job resume`.

## Cancel

- `job cancel` and `job-runs cancel` record a cancel request in the app, then Snowflake stops the job service. The
  job gets SIGTERM, which dlt takes as a graceful stop, and SIGKILL when its grace period ends. The grace period is
  at most 20 s, because Snowflake kills the container soon after.
- The job run closes within about a minute. It is `cancelled`, unless the job completed first.
- Stopping the Snowflake task run in Snowflake does not stop the job: the job service goes on until the timeout of
  its job. Cancel with the commands instead.

## Timeouts, concurrency and cost

- `execute.timeout` of a job sets its maximum run time and its grace period. The defaults of a batch job are 2
  hours and 20 s. At the timeout the job gets the same stop as a cancel, and the job run is `cancelled`, with no
  follow-ups.
- When the runner does not stop the job, the run procedure cancels the job service about 10 minutes after the
  timeout, and the job run is `failed`. So a task runs at most about 130 minutes with the defaults.
- `execute.concurrency` is the overlap policy of the Snowflake task: `1` allows no overlap, and a scheduled run that
  starts while the job runs is `SKIPPED` in the task history.
- The compute pool bills while job services run on it, and the warehouse while it runs the tasks and the queries of
  the jobs. Both suspend when idle. A longer timeout, a higher concurrency or a tighter schedule spends more
  credits: ask first, then change the job and deploy.

## Skipped job runs, from `control_plane` up

dltHub can decline a job run that does not need to run now. `job-runs info` shows the reason.

| The reason | Next |
|---|---|
| the job is paused in dltHub | ask the user: someone paused it in dltHub, not in Snowflake |
| the job is at its concurrency limit | nothing: the running job run goes on |
| the job run is outside the interval of the job, or the interval is covered | nothing, when the interval is as declared |
| an upstream job is not fresh | let the upstream job run first, then this one |
| the trial or the credits of the organization are used up | an owner of the dltHub organization |

A skipped job run starts no follow-ups, its Snowflake task run succeeds, and the next schedule runs as usual. Any
other refusal of dltHub fails the job run.

## Redeploying while jobs run

Each deploy records a deployment version in the app. A job run takes its job definition from the version that its
job service started with, so a job run in progress finishes as it started, and the next job runs use the new
version. Deploy while jobs run.
