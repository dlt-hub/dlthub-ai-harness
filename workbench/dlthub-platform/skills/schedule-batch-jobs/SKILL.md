---
name: schedule-batch-jobs
description: "Use when deployed batch jobs should run together on the dltHub platform: a job after one or several other jobs, a time window from the scheduler, a freshness check, a refresh or a backfill of a chain of jobs, or a job that is skipped or gets an empty interval, for follow-ups, intervals and freshness in the remote workspace. Not for the trigger in the decorator (define-and-debug-jobs-locally)."
argument-hint: "[job-or-selector] [environment]"
---

# Schedule batch jobs on the dltHub platform

Triggers, intervals and freshness checks are declared in code and run only in the remote workspace: a local run
starts one job, waits for no trigger, starts no follow-up job and checks no freshness. This skill picks the right
declaration with the user and proves in the remote workspace that the jobs run as planned.

**Reference**: [Triggers and scheduling](https://dlthub.com/docs/hub/pipeline-operations/triggers.md) ·
[Incremental transformations: the scheduler interval](https://dlthub.com/docs/hub/transformations.md#the-scheduler-interval) ·
`refresh-runs.md` of (`define-and-debug-jobs-locally`)

Parse `$ARGUMENTS`: `job-or-selector` (optional) and `environment` (optional). Add `--environment <name>` to
every remote command when it is not the default one, and name the environment and its workspace deployment in what
you tell the user (`uv run dlthub workspace info`).

## Blockers

- **A cadence spends budget on every job run.** Propose it and get a yes. The same for a refresh of a chain.
- **A refresh run drops or truncates production data** in every job that sets `auto_refresh_pipeline_mode`. Get an
  explicit yes, and say which jobs it reaches (step 5).
- **The jobs are deployed**: (`deploy-workspace`). Code changes go through (`define-and-debug-jobs-locally`),
  step 2, and a new deployment.

## 1. Read the job graph

```sh
uv run dlthub -v local info                                # every job with its triggers
uv run dlthub local info --show-manifest --profile prod    # per job: triggers, interval, freshness
```

Draw the chain for the user: which job runs on a schedule, which jobs follow it, which ones wait for it.

## 2. Pick what each job needs

| The user wants | Use | Docs |
|---|---|---|
| a job on a cadence | a schedule | [basic triggers](https://dlthub.com/docs/hub/pipeline-operations/triggers.md#basic-triggers) |
| a job right after another one | a follow-up trigger | [follow-up triggers](https://dlthub.com/docs/hub/pipeline-operations/triggers.md#follow-up-triggers) |
| a job once, after several jobs | a follow-up trigger and a freshness check for each of them | [wait for several upstream jobs](https://dlthub.com/docs/hub/pipeline-operations/triggers.md#wait-for-several-upstream-jobs) |
| each job run processes its own time window | an interval with a schedule | [scheduler-driven intervals](https://dlthub.com/docs/hub/pipeline-operations/triggers.md#scheduler-driven-intervals) |
| a job that never reads data that is still loading | a freshness check | [freshness checks](https://dlthub.com/docs/hub/pipeline-operations/triggers.md#freshness-checks) |
| a reload that goes down a chain | a freshness check on each link: step 5 | [refresh cascade](https://dlthub.com/docs/hub/pipeline-operations/triggers.md#refresh-cascade) |

- A transformation or a dbt job after its ingestion gets the same schedule and `interval` as the ingestion job, and a
  freshness check on it. Then it processes the same window, and a refresh of the ingestion reaches it. Its
  incremental takes the interval of the job: the transformations docs above. The chain in code is
  **transformations** → `run-transformations-in-jobs`.
- A follow-up trigger (`.success`) fits only a job that needs no window and no refresh: it gets neither.
- The declaration in code is (`define-and-debug-jobs-locally`), step 2. Its step 5 runs a window or a refresh run
  on this machine first.

**STOP**: show the chain with its cadence and get a yes. Then declare it in code and deploy (`deploy-workspace`):
its step 6 for jobs that are deployed already, its steps 2 to 5 for new jobs.

## 3. Know what the scheduler does

| Start of a job | What the job run gets |
|---|---|
| the first job run of a job | `refresh` is true. A job with an interval gets `interval.start` up to the last tick |
| a scheduled job run | the interval from the end of the last one to the tick. After a pause or missed ticks it covers all of them |
| a start by hand of a job with a cron schedule | an empty interval (`interval_start` equals `interval_end`) when no tick was missed: nothing to process |
| a follow-up job | starts after each successful job run of its upstream job, also after a start by hand and while schedules are paused |
| a job with a freshness check | is skipped at its own tick while the latest job run of the upstream job failed, is running or is behind. A skipped start leaves no job run. When the upstream job run completes, the scheduler starts the job at once, if it is not paused and has an interval to process: one job run covers the whole range that it missed |

A new scheduled job does not run at the deployment: its first job run is at the next tick.

## 4. Prove it in the remote workspace

```sh
uv run dlthub job info <job>                    # `Next run`
uv run dlthub job runs list                     # `Trigger` of a follow-up: job.success:jobs.<module>.<job>
uv run dlthub job runs info <job> [<run number>]  # `Interval start` and `Interval end` of a job run
```

Start the first job of the chain once (`uv run dlthub run <job> -f`), then check each link:
- the follow-up job has a job run with the follow-up trigger;
- each job run has the interval that step 3 says;
- a start that a freshness check stops prints
  `The runtime skipped the job because one or more upstream freshness checks failed`, with the upstream job and the
  reason. Fix the upstream job, not the skipped one.

## 5. Refresh and backfill

Missed ticks need nothing: the next job run of a job with an interval covers them.

A **refresh** loads again from the start:

```sh
uv run dlthub run <job> --refresh -f            # one job
uv run dlthub job trigger <selector> --refresh  # every deployed job that matches; --dry-run lists them
```

| Job | What the refresh does |
|---|---|
| the job that you refresh | its job run gets `refresh` true, and its interval starts again at `interval.start` |
| a job with a freshness check on it | starts when that refresh run completes, with `refresh` true and its own interval from `interval.start`. The jobs with a freshness check on it follow in the same way, down the chain |
| a job that only follows with `.success` | starts after the refresh run, with `refresh` false: it reloads nothing |
| a job with `refresh_propagation="block"` | gets no refresh, and nothing behind it |
| a dbt job | `dlthub.dbt.run` ignores the refresh signal: the job reloads its models only when its code passes `--full-refresh` in a refresh run (**transformations** → `run-transformations-in-jobs`, `dbt-jobs.md` step 5). Read the job code and say which models it rebuilds. What `auto_refresh_pipeline_mode` does to the pipeline of a dbt job is not verified yet: say so |

<!-- TODO: verify on a deployed chain what a refresh run with auto_refresh_pipeline_mode does to a dbt job -->

- So a chain that must reload together needs a freshness check on each link, not only a follow-up trigger.
- `--dry-run` lists the jobs that the selector matches, not the ones that the refresh reaches. Read them from
  the manifest: every job with a `freshness` entry on a refreshed job.
- The signal alone reloads nothing: a job reloads its pipelines with `auto_refresh_pipeline_mode`, see
  `refresh-runs.md` of (`define-and-debug-jobs-locally`).

**STOP**: name the jobs that the refresh reaches and what each one reloads. Get an explicit yes.

## Handovers

- A trigger, an interval or a freshness check in the code → (`define-and-debug-jobs-locally`), step 2.
- Pause, resume, start and cancel → (`maintain-dlthub-jobs`).
- A job run of the chain failed → (`debug-workspace-deployment`).
