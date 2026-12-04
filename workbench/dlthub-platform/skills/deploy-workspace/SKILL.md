---
name: deploy-workspace
description: "Use when a workspace connected to the dltHub platform deploys its jobs: a first deployment, new jobs, a redeploy, the first remote run, schedules switched on, what a deployment will change, a deploy that fails or warns, for a deployment where a new job runs once by hand before its schedule. Not for a workspace that is not checked (prepare-deployment) or not connected (setup-remote-workspace)."
argument-hint: "[job-name] [environment]"
---

# Deploy and run on the dltHub platform

A deployment uploads the code and the settings files of one environment and makes the jobs of the deployment
module the jobs of its workspace deployment. From then on the triggers start the jobs.

Steps 3 to 5 are for **new jobs**: every job of a first deployment, or the jobs added to a workspace deployment.
A new job runs once by hand, with the user watching, before its schedule is on. The jobs that are already deployed
keep running on their schedules: never pause them for a deployment. A deployment that only changes deployed jobs
is step 6.

**Reference**: [Deployments](https://dlthub.com/docs/hub/pipeline-operations/deployments.md#deploying-with-dlthub-deploy) ·
[How a job gets its profile](https://dlthub.com/docs/hub/pipeline-operations/profiles.md#how-a-job-gets-its-profile) ·
`uv run dlthub deploy --help`

Parse `$ARGUMENTS`: `job-name` (optional), the job to run first. `environment` (optional): add
`--environment <name>` to every command below and pass `environment` to the `dlthub_*` tools. Without it, a command
works with the environment of the active profile when that profile is a remote one, else with `prod`.

## Blockers

- **The workspace is ready and connected.** `uv run dlthub workspace info` must show `Workspace`, `Environment`
  and the jobs that a deployment finds. When it prints `To connect or create a workspace`, or the jobs are missing,
  go back: (`setup-remote-workspace`) for the connection, (`prepare-deployment`) for the jobs and the `prod`
  profile.
- **Say where you deploy.** Take the environment and the workspace deployment from that output and name both in the
  plan of step 2: "Deploy to `prod` (`ingest`)". The output of `deploy` names neither.
- **A change of instance size, timeout or trigger cadence gets a yes of its own**, in a deployment without other
  changes: (`size-job-instance`) for the size.

## 1. What the platform needs on top

```sh
uv run dlthub deploy --show-requirements    # what the platform installs; needs no login
```

- **The platform installs what `uv.lock` pins.** The `main` group must list versions (`dlt==1.33.0`). Names
  without versions mean that the platform installs the latest release of each: go back to (`prepare-deployment`),
  which checks that every package is in `pyproject.toml` and `uv.lock`.
- **A package that only some jobs need goes into a dependency group**:
  [Dependency groups](https://dlthub.com/docs/hub/pipeline-operations/job-configuration.md#dependency-groups).
- **Every file of the project folder is uploaded**, unless `.gitignore` excludes it. Exclude data, state and
  scratch folders: a large upload fails with `HTTP 413`.
- **A dbt job needs its adapter on the platform.** `--show-requirements` must list the dbt adapter of the
  destination of each environment that you deploy to. When it doesn't, go back to (`prepare-deployment`), item 4.

## 2. Check what the deployment changes

```sh
uv run dlthub deploy --dry-run
```

It changes nothing and prints the plan:

```text
New jobs:
  + load_commits (trigger: schedule:0 3 * * *)
  + build_report

Updated jobs:
  ~ load_issues (trigger: schedule:0 * * * *)

Archived jobs:
  - old_report

Unchanged jobs:
    dashboard
```

Only this output has the plan. No `dlthub_*` tool returns it: `dlthub_list_jobs` lists the jobs that are deployed
already.

Read it with the user:
- **`New jobs:`** go through steps 3 to 5. On a first deployment that is every job.
- **`Updated jobs:`** deploy together with the new ones and need nothing more. Without a new job, go to step 6.
- **`Archived jobs:`** are no longer in the deployment module: their triggers stop, their job runs stay.
- **Warnings**, for example that `access` has no settings files and the jobs that only read run with `prod`:
  (`configure-job-profiles`), step 3.
- **The profile of each job**: `uv run dlthub local info --show-manifest --profile prod` has it under `require`.
- **Triggers**: a schedule spends budget on every job run. Propose the cadence, do not assume it.

**STOP**: show the environment, the workspace deployment, the changes, and for each new job with a schedule which
way of step 3 it takes. Get an explicit yes.

## 3. Deploy, new jobs without a running schedule

A new job with a `schedule` or `every` trigger must not start by itself before the user saw one job run of it.
New jobs without such a trigger, and updated jobs, deploy as they are.

**Best: remove the schedule.** Take the `schedule` or `every` trigger off each new job in the code, and write the
removed triggers into the plan you show: they come back in step 5. Then deploy:

```sh
uv run dlthub deploy
```

- The plan lists such a job without a trigger (`+ load_commits`), and it starts only by hand.
- Leave the other triggers in. A follow-up job still starts after its upstream job, so step 4 runs the chain.
- A job that declares `interval` cannot lose its schedule (`has interval but no schedule or every trigger`).
  Pause it by name.

**Or pause the new jobs by name**, for a job with an interval, or when the user does not want the code changed:

```sh
uv run dlthub deploy && uv run dlthub job pause <job> <job>    # several job names in one command
uv run dlthub job list        # `(paused)` after the new jobs only
```

- Name only the new jobs that have a schedule. A name without one ends the command with an error
  (`has no scheduled run to pause`), after it paused the others.
- **Never pause with a selector** (`batch`, `"schedule:*"`, `"every:*"`): it also pauses the jobs that are
  already deployed, and their scheduled job runs stop until someone resumes them.
- A tick that falls between the two commands starts the job. For a job that runs every few minutes, remove the
  schedule.

`deploy` ends with a count, for example `3 added, 0 updated, 0 archived`. A scheduled job never runs at the
deployment itself: its first job run is at the next tick of its schedule.

## 4. Run each new job once by hand

```sh
uv run dlthub run <job> -f      # deploys the code first, starts one job run, follows its logs
```

- The banner shows `profile`, `workspace` and `environment`: check all three. The last line has the status:
  `Run # 1 of job jobs.<module>.<job> finished with status: completed`. The command exits with `1` when the job run
  failed: continue with (`debug-workspace-deployment`).
- Start with the first job of a chain. Its follow-up jobs start when it succeeds, also when it has no schedule or
  is paused: tell the user before you start it.
- The first job run of a job is a refresh run (`run_context["refresh"]` is true), and a job with an interval gets
  everything from `interval.start` up to the last tick.
- `skipped the job because one or more upstream freshness checks failed`: the upstream job has no completed job
  run yet. Run the upstream job first. No job run is recorded for a skipped start.
- After a good job run, check the data with the toolkit that built the pipeline, for example
  **rest-api-pipeline** → `validate-data`. A dbt job: the job run runs `dbt deps`, `dbt seed` and `dbt run` only,
  no dbt tests and no snapshots. A model has a row count only where the dbt adapter reports one (tables and
  incremental models on Postgres and BigQuery, incremental models on Snowflake) or the job sets `count_rows`.
  Check the models with the validation step of **transformations** → `create-dbt-models` (or
  `connect-dbt-project` for an existing project).

## 5. Switch the schedules of the new jobs on

**STOP**: get a yes. From here the jobs run without anyone watching.

Removed schedules: put each trigger back and deploy. The plan now lists these jobs under `Updated jobs:` with
their trigger.

```sh
uv run dlthub deploy --dry-run && uv run dlthub deploy
```

Paused jobs: resume them by name.

```sh
uv run dlthub job resume <job> <job>
```

Then check each job: `uv run dlthub job info <job>` shows `Next run`. The first scheduled job run goes on where the
job run by hand ended: it is no refresh run, and its interval starts there.

## 6. Redeploy after a change

Triggers and options are code: change the code, read the plan (step 2), then `uv run dlthub deploy`. Pause
nothing: a deployed job keeps its schedule, and a paused job stays paused. `uv run dlthub run <job> -f` deploys and
runs one job in one step. A changed secret needs no deployment: (`maintain-dlthub-jobs`), step 6.

## Handovers

- The jobs run on their schedules → day-to-day work is (`maintain-dlthub-jobs`), the morning check is
  (`daily-workspace-health`).
- A job run failed → (`debug-workspace-deployment`).
- Follow-ups, intervals, freshness and refresh → (`schedule-batch-jobs`).
- A notebook, a dashboard or an MCP server → (`serve-data-apps`).
- A staging or ci environment → (`add-environment-to-dlthub`).
