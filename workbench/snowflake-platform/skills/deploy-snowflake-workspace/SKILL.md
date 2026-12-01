---
name: deploy-snowflake-workspace
description: "Use when declared jobs that ran locally should run on Snowflake: deploy or redeploy after a code change, the first job run there, schedules and follow-up triggers, or the user asks which jobs can run on Snowflake, for a deployment with the SPCS Context Runner and its first job runs. Not for the first setup (setup-snowflake-workspace) or failed job runs (maintain-snowflake-jobs)."
argument-hint: "[job-name] [environment]"
---

# Deploy and run on Snowflake

Deploy builds a workspace image from your code, pushes it to Snowflake and creates one Snowflake task per batch
job. Then each job run is a job service that runs the image.

**Reference**: `uv run dlthub snowflake deploy --help` · in a clone of the plugin repository
(`dlthub-on-snowflake-starter`), `README.md` § Daily commands and `docs/ARCHITECTURE.md` § Concept mapping and
§ Limitations

Before you start, (`prepare-deployment`) found the workspace ready (the jobs, their triggers, a local debug run of each
job, production-safe scripts), and the workspace setup and the data connection are done. When one is missing, go
back to it.

Parse `$ARGUMENTS`: `job-name` and `environment`, both optional. The commands below work with the environment of the
active profile when that profile is a remote one, then with the default environment, `prod`. For another one, add
`--environment <name>` to every command, and pass `environment` to the Snowflake MCP tools. Never make a profile
active or set an environment variable for it. A new environment starts in (`add-environment-to-snowflake`).

## 1. What Snowflake runs, and what it does not

Check the jobs against the limits before anything deploys, and tell the user which jobs will not run:

| In the workspace | On Snowflake today |
|---|---|
| a notebook, a dashboard, an app, an MCP server | not deployed: deploy skips it with `<job>: the job is interactive. Deploy skips it` |
| a job that declares `freshness` | deploy stops and deploys nothing: ``data residency `isolated` does not support freshness``. Ask the user: a follow-up trigger on its upstream (`job.success`) in place of the constraint, or leave the job out |
| a job that reads the interval of the scheduler | a job run gets no interval. A job can take one from its Snowflake task: see `dlthub_snowflake.current.task_interval` |
| a trigger other than `every`, `schedule`, `job.success` and `job.fail`, for example `tag` or `webhook` | deploy skips the trigger with `has no Snowflake equivalent`. The job deploys and starts only by hand |
| an agent job | not tested on Snowflake: tell the user before you deploy one |

The reason is the residency level of the dltHub app: (`setup-snowflake-workspace`), **What runs on Snowflake today**.

The image installs only what `uv.lock` has: a package that a job imports must be in it (`uv add <package>`).

The image builds on `.dlthub/snowflake/deploy/Dockerfile`. The first deploy or dry run creates it from a template,
and deploy never overwrites it. When a job needs more than Python packages in the image (system packages,
certificates, an SSH client for a bastion host), change that file and commit it. Keep `FROM ${DLTHUB_BASE_IMAGE}` in
its last stage, and keep keys out of the image: the job reads them from its secrets. A bastion host on port 22 needs
an external access integration that allows it (`external_access_integration` in `[snowflake.deploy]`); the default
one allows only port 443.

## 2. Check what will deploy

```sh
uv run dlthub snowflake deploy --show-manifest     # every job with its type, triggers and profile; needs no connection
uv run dlthub snowflake deploy --show-dockerfile   # the Dockerfile of the workspace image; needs no connection
uv run dlthub snowflake deploy --dry-run           # the plan with its warnings, and the SQL in .dlthub/snowflake/deploy/<environment>/
```

The manifest lists the interactive jobs too. The plan of the dry run says which jobs and triggers deploy skips.

Read the plan with the user:
- **jobs**: new, changed, removed and unchanged. A removed job drops its Snowflake task.
- **triggers**: which schedule each job gets, and every trigger that deploy skipped.
- **profiles and secrets**: the profile each job runs with, and the secrets files that deploy pushes. Names only.
- **warnings**: for example a job with read access that falls back to `prod`, or a skipped interactive job.
- **the jobs of step 1 that will not run**, each with its reason.

**STOP**: get an explicit yes for the plan. A deploy changes Snowflake tasks that may run on a schedule.

## 3. Deploy

```sh
uv run dlthub snowflake deploy
```

- `--paused` keeps the schedules of new and changed Snowflake tasks suspended. Offer it for the first deploy: the
  user runs each job by hand first, then resumes the schedules.
- The first deploy connects the workspace to the dltHub app and writes the ids it got to `.dlt/config.toml`
  (`[runtime] organization_id`, `[workspace.environment.<environment>] workspace_id`). Commit that file.
- Deploy writes the record of the deployment to `.dlthub/snowflake/deploy/<environment>/`. Commit it too: it shows
  what is deployed.
- Deploy changes only the Snowflake tasks whose job or shared settings changed. Run it again after every code change.

When deploy stops with an error, the message says what happened, why and what to run. An error that names an admin
goes to `setup-snowflake-workspace` step 6.

## 4. Run a job on Snowflake

```sh
uv run dlthub snowflake run load_github_actions -f
```

`run` deploys first, starts one job run and follows its logs until it ends. The start shows the ids of the job run:

```txt
Starting load_github_actions (pipelines)  [remote]
  profile:    prod
  workspace:  ANALYTICS.DLTHUB_GITHUB_ACTIONS
  dltHub Run ID:          343257e6-1798-460a-86be-02d3096a327b
```

- `-c KEY=VALUE` sets a job input. `--refresh` runs the job from scratch: ask first, it reloads the data.
- `trigger <job>` starts a deployed job without a deploy.
- Ctrl-C stops the following, not the job run.
- Exit code 1 means the job run failed or was cancelled: continue with (`maintain-snowflake-jobs`).

After the first good job run, check the data where the data connection says it lands, with the toolkit that built
the pipeline, for example **rest-api-pipeline** → `validate-data`.

## 5. Schedule the jobs

Schedules and follow-ups are triggers in the decorators of the jobs, not CLI commands: (`define-and-debug-jobs-locally`)
defines them.

- On Snowflake: `every`, `schedule` (five-field cron), `job.success`, `job.fail` and manual triggers work. The
  upstream of a follow-up must be a batch job on Snowflake too. Step 1 has what does not work.
- The timezone of the schedules is `timezone` in `[snowflake.deploy]` (`UTC`), or `require={"timezone": ...}` on a
  job. Use a name (`Europe/Berlin`), not an offset.
- **Ask first.** A schedule spends credits on every job run. Propose the cadence and ask for a yes. The same goes
  for `execute={"timeout": ...}`, `execute={"concurrency": ...}` and `require={"instance": {"size": ...}}`
  (`xsmall` to `large`).

Then deploy again (step 2 and 3) and check:

```sh
uv run dlthub snowflake job list    # every job, its trigger, whether its schedule is on, its latest job run
uv run dlthub snowflake job resume <job>   # when the job was deployed with --paused
```

## 6. Hand over

- The jobs run on Snowflake. Day-to-day work (job runs, logs, failures, pause, cancel) is (`maintain-snowflake-jobs`).
- A second deployment of the same workspace (ci, staging) is (`add-environment-to-snowflake`).
- When the CDM of a transformation is loaded, offer a semantic view on it (`create-snowflake-semantic-view`).
- For what deploy created in Snowflake, read `docs/ARCHITECTURE.md` § The workspace schema, § The data schemas and
  § Job runs on Snowflake tasks, or (`maintain-snowflake-jobs`) and its `snowflake-objects.md`.
