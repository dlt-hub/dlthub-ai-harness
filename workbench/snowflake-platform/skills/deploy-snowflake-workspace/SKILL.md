---
name: deploy-snowflake-workspace
description: "Use when declared jobs that ran locally should run on Snowflake: deploy or redeploy after a code change, the first job run there, schedules and follow-up triggers, a job needs more CPU, memory or a GPU, environment variables, or egress to an API or host outside Snowflake (require.instance, egress_hosts, workspace_integration, external access integration), or the user asks which jobs can run on Snowflake, for a deployment with the SPCS Context Runner, the instance of each job and its first job runs. Not for the first setup (setup-snowflake-workspace) or failed job runs (maintain-snowflake-jobs)."
argument-hint: "[job-name] [environment]"
---

# Deploy and run on Snowflake

Deploy builds a **workspace image** from the code, pushes it to Snowflake and makes each batch job a Snowflake task
in the workspace schema. Each job run is a job service that runs the image. A new job runs once by hand, with the
user watching, before its schedule is on.

**Reference**: [Deployments](https://dlthub.com/docs/hub/pipeline-operations/deployments.md) ·
[Triggers](https://dlthub.com/docs/hub/pipeline-operations/triggers.md) ·
[job-instance.md](job-instance.md): size, compute pool, environment variables and egress of a job ·
[workspace-image.md](workspace-image.md): what goes into the image, the Dockerfile, an image built in CI

Parse `$ARGUMENTS`: `job-name` (optional), the job to run first, and `environment` (optional). For another
environment than the default one, name it on every call: (`add-environment-to-snowflake`) has the rule.

## Blockers

- **The workspace is ready.** (`prepare-deployment`) checked the jobs, a local run of each and the scripts; a dry
  run passed (`setup-snowflake-workspace`); the data connection is set (`setup-snowflake-data-connection`). Go back
  to the one that is missing.
- **Say where you deploy**: the environment and the workspace schema from `uv run dlthub snowflake info`, for
  example "`prod` → `ANALYTICS.DLTHUB_GITHUB_ACTIONS`".
- **Ask first** for a schedule, a timeout, a concurrency limit, an instance size or a GPU: each spends credits on
  every job run ([job-instance.md](job-instance.md), `job-runs.md` of (`maintain-snowflake-jobs`)). One yes covers
  one change.

## 1. Check the jobs against what Snowflake runs

Tell the user which jobs will not run as they do locally, before anything deploys:

- **A job that declares `freshness`**: at `isolated`, deploy stops. Ask: a `job.success` trigger on the upstream
  job, leave the job out, or a higher level (`connect-to-dlthub`).
- **A job that takes the interval of the scheduler**: at `isolated`, it gets none. It can take the window of its
  Snowflake task: `dlthub_snowflake.current.task_interval(run_context['refresh'])` around its pipeline runs. From
  `control_plane` up, dltHub gives the interval.
- **Notebooks, dashboards, apps and MCP servers** do not deploy. Only `every`, `schedule` (five-field cron),
  `job.success`, `job.fail` and manual triggers do, only the first timed trigger of a job becomes its schedule, and
  a follow-up needs an upstream batch job of this workspace. Deploy skips the rest and warns.
- **An agent job** is not tested on Snowflake: say so before it deploys.

The image installs only what `uv.lock` pins: a package that a job imports must be there (`uv add <package>`).

## 2. Read the plan

```sh
uv run dlthub snowflake deploy --dry-run   # the SQL goes to .dlthub/snowflake/deploy/<environment>/
```

Read the dry run with the user:
- **jobs**: the new, the updated and the archived ones. An archived job's Snowflake task is suspended, never
  dropped: its history stays. A job that comes back is a new job.
- **triggers**: the schedule of each job, and every trigger and job that deploy skips.
- **profiles and secrets**: the profile of each job and the secrets files that deploy pushes. Names only.
- **the image**: a job that needs system packages, certificates or an SSH client →
  [workspace-image.md](workspace-image.md).

**STOP**: show the environment, the workspace schema, the changes and the jobs of step 1 that will not run. Get an
explicit yes.

## 3. Deploy

```sh
uv run dlthub snowflake deploy --paused   # the first deploy, or a deploy with new scheduled jobs
uv run dlthub snowflake deploy            # a deploy that changes deployed jobs only
```

- `--paused` keeps new schedules suspended: a new job, a job back from the archive, or a job that had no schedule
  before. A deployed job keeps its state, paused or on.
- Deploy changes only the Snowflake tasks whose job or shared settings changed, one at a time. It is not one
  transaction: when a change fails, deploy restores that task, and the next deploy finishes the rest. When the
  image build fails, the deployed jobs stay as they were.
- Deploy while jobs run: a job run keeps the version that it started with (`job-runs.md` of
  (`maintain-snowflake-jobs`)).
- Commit what deploy wrote: `.dlt/config.toml` and `.dlthub/snowflake/deploy/` (`setup-snowflake-workspace`,
  step 4). An error that names an admin: (`setup-snowflake-workspace`), step 6.

## 4. Run each new job once by hand

```sh
uv run dlthub snowflake run load_github_actions -f   # deploys with new schedules paused, starts one job run, follows it
```

- The start shows the profile and the workspace schema: check both. The other commands take the dltHub Run ID.
- `-c KEY=VALUE` sets a job input. An input is never a secret: it reaches the task history, the query history and
  the container.
- `--refresh` runs the job from scratch and reloads its data: ask first. A first job run is no refresh unless it
  asks for one, or dltHub answers one.
- Start with the first job of a chain: its follow-ups start when it ends, also when their schedules are paused.

When the job run fails → (`maintain-snowflake-jobs`). After the first good job run, check the data with the toolkit
that built the pipeline, for example **rest-api-pipeline** → `validate-data`.

## 5. Switch the schedules on

**STOP**: get a yes. From here the jobs run without anyone watching. At `isolated`, nobody is told when a job
fails: tell the user to check `job list`, or to ask the admin for a task alert.

```sh
uv run dlthub snowflake job resume <job> <job>   # name the new jobs; a selector also resumes jobs paused on purpose
uv run dlthub snowflake job list
```

Triggers are code: (`define-and-debug-jobs-locally`) changes them. The timezone of the schedules is `timezone` in
`[snowflake.deploy]` (`UTC`) or `require={"timezone": ...}` on a job: a name such as `Europe/Berlin`, never an
offset. A new trigger needs a deploy (steps 2 and 3).

## 6. Size, environment variables and egress of a job

A job sets its size, its environment variables and its own egress in `require.instance`, and the workspace adds
egress for all its jobs in `[snowflake.deploy]`. Read [job-instance.md](job-instance.md): what fits the compute pool,
what each choice of egress allows, and what needs an admin. Ask the user for the size, the hosts and the ports, and
get a yes for each change. A change needs a deploy (steps 2 and 3).

## Handovers

- The jobs run → day-to-day work, failures, pause and cancel are (`maintain-snowflake-jobs`).
- A second deployment of the same workspace, ci or staging → (`add-environment-to-snowflake`).
- Freshness, intervals or traces in dltHub → (`connect-to-dlthub`).
- The CDM of a transformation is loaded → offer a semantic view (`create-snowflake-semantic-view`).
- What deploy created in Snowflake → `snowflake-objects.md` of (`maintain-snowflake-jobs`).
