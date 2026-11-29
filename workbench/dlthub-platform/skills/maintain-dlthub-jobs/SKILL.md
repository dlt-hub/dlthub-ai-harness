---
name: maintain-dlthub-jobs
description: "Use when the user works with jobs deployed on the dltHub platform: which jobs and job runs are there, pause or resume a schedule, start, trigger, refresh or cancel a job, a variable or a changed secret, alerts, the job inspector and the model of agent jobs, for the daily operation of deployed jobs. Not for a failed job run (debug-workspace-deployment) or a code change (deploy-workspace)."
argument-hint: "[job-or-selector] [environment]"
---

# Maintain jobs on the dltHub platform

**Reference**: [Monitoring and debugging](https://dlthub.com/docs/hub/pipeline-operations/monitoring.md) ·
[Environment variables](https://dlthub.com/docs/hub/pipeline-operations/environment-variables.md) ·
`uv run dlthub job --help`

Parse `$ARGUMENTS`: `job-or-selector` (optional) and `environment` (optional).

- **The environment.** Every command takes `--environment <name>` and every `dlthub_*` tool an `environment`
  argument. Without it, a call works with the environment of the active profile when that profile is a remote one,
  else with `prod`. Start with `uv run dlthub workspace info`: it shows `Workspace` and `Environment`. Name both in
  what you tell the user.
- **A job** is its name (`load_commits`), its job ref (`jobs.github_pipeline.load_commits`) or a selector that
  matches several jobs: `batch`, `interactive`, `schedule:*`, `every:*`, `tag:<name>`.

## Blockers

- **Every command of steps 2 to 6 and step 8 changes what runs.** Show the command, say which jobs it matches and
  get a yes.
  With a selector, look first: `job trigger` and `job cancel` take `--dry-run`, and `job list <selector>` shows the
  jobs that `job pause` and `job resume` match.
- **A refresh run drops or truncates production data** when the job sets `auto_refresh_pipeline_mode`. Get an
  explicit yes for it.
- **Never type a secret value in a command or in the chat.** The user sets it (step 6).

## 1. See the state

```sh
uv run dlthub job list                      # every job: profile, environment, trigger, `(paused)`
uv run dlthub job list --archived           # also the jobs that a deployment removed
uv run dlthub job info <job>                # one job: `Next run`, trigger, profile
uv run dlthub job runs list [<job>]         # job runs, newest first: status, trigger, duration
uv run dlthub job runs list --running       # only the job runs that have not ended
uv run dlthub job logs <job> [<run number>] # the log of the latest or of one job run; -f follows it
```

MCP: `dlthub_list_jobs`, `dlthub_get_job`, `dlthub_list_job_runs`, `dlthub_get_job_run` and
`dlthub_get_job_run_logs` read the same. There is no tool for the steps below.

A start that a freshness check skips leaves no job run: a job without a job run in its window may have been
skipped, not stopped.

## 2. Pause and resume schedules

```sh
uv run dlthub job pause <job>                   # or all of them: "schedule:*" "every:*"
uv run dlthub job resume <job>
```

- Only a job with a schedule can be paused. A paused job still starts by hand, and its follow-up jobs still start.
- `job resume` prints `The first run covers the whole period it was paused for`: a job with an interval then
  processes the whole pause in one job run. Tell the user before a long pause ends.

## 3. Start a job

```sh
uv run dlthub run <job> -f                      # deploys the code first, then one job run with its logs
uv run dlthub job trigger <selector> --dry-run  # the deployed jobs that match, starts nothing
uv run dlthub job trigger <selector>            # starts them from the deployed code
uv run dlthub pipeline run <pipeline> -f        # the job that is bound to a pipeline with @run.pipeline
```

- `run` deploys what is on this machine. To start what is deployed, use `job trigger`.
- A job with a cron schedule and an interval, started by hand, gets an empty interval when no tick was missed
  (`interval_start` equals `interval_end`): it has nothing to process. To load a window again, use a refresh.
- A successful job run starts its follow-up jobs.

## 4. Cancel

```sh
uv run dlthub job cancel <selector> --dry-run   # the job runs that it would cancel
uv run dlthub job cancel <selector>             # every running job run of the jobs
uv run dlthub job runs cancel <job> [<run number>]
```

## 5. Refresh and backfill

```sh
uv run dlthub run <job> --refresh               # one job, after a deployment
uv run dlthub job trigger <selector> --refresh  # the deployed jobs that match
```

- A refresh starts the interval of the job again at `interval.start`, and the job gets `run_context["refresh"]`.
  It reloads data only with `auto_refresh_pipeline_mode`: `refresh-runs.md` of (`define-and-debug-jobs-locally`).
- The refresh goes on to the jobs that declare a freshness check on the job. `--dry-run` lists only the jobs that
  the selector matches, not the ones that the refresh reaches: (`schedule-batch-jobs`), step 5.
- Missed ticks need no backfill command: the next job run of a job with an interval covers them.

## 6. Variables and secrets

A **variable** is set in the workspace deployment and reaches every job run as an environment variable. It wins
over the settings files. Only a workspace owner can set one.

```sh
uv run dlthub variable list
printf '%s' 'INFO' | uv run dlthub variable set LOG_LEVEL --plain --workspace    # every profile
uv run dlthub -y variable delete LOG_LEVEL --workspace    # `-y` confirms: a non-interactive run cannot ask
```

- A secret: give the user the command and let them run it in their terminal. It reads the value from stdin and
  never shows it again: `uv run dlthub variable set SOURCES__GITHUB__API_KEY --secret --profile prod`.
- `--workspace` sets it for every profile, `--profile <name>` for the jobs of one profile.

A **secret in a settings file** (`.dlt/prod.secrets.toml`): the user changes it with (`setup-secrets`), then it is
uploaded without a code deployment. The next job runs use it:

```sh
uv run dlthub workspace configuration sync --dry-run
uv run dlthub workspace configuration sync
```

## 7. Alerts

Alerts for failed or successful job runs go to email or Slack. They are set in the dltHub web app, under
**Settings**, **Alerts** of the workspace deployment, not in code and not with the CLI. `uv run dlthub show` opens
the web app. Docs: [email](https://dlthub.com/docs/hub/notifications/email.md),
[Slack](https://dlthub.com/docs/hub/notifications/slack.md).

## 8. Let the job inspector diagnose failures

`job-inspector` is a background agent that comes with the platform toolkit. As a job it starts after a job run
fails, reads that job run, its log and the trace of its pipeline run, and reports a diagnosis with a proposed fix.
It reads no data and changes nothing.

1. Declare it in the deployment module and add its name to `__all__`:

   ```py
   from dlt.hub import run

   job_inspector = run.agent(
       "dlthub-platform:job-inspector",
       trigger="job.fail:tag:ingest",    # the jobs that it watches: here every job with the tag `ingest`
   )
   ```

   `uv run dlthub -v local info` then lists `job_inspector` with `after <job> fails`.
   `Cannot resolve agent 'dlthub-platform:job-inspector'` means that the toolkit is not installed in this workspace.
2. The deployment gives it `no-access`, the profile without data access: no destination credential reaches the
   model. Declare no profile on it.
3. Give the agent jobs a model and its key. Ask the user which way they keep them, and use one of the two:

   - **In the shared settings files**, the `[agent]` section. The key is a placeholder that (`setup-secrets`) writes
     and the user fills in: never put it in a command or an `export`. A deployment uploads the files; a workspace
     that is already deployed takes them with `uv run dlthub workspace configuration sync` (step 6).

     ```toml
     # .dlt/config.toml
     [agent]
     model = "anthropic:claude-sonnet-5"

     # .dlt/secrets.toml
     [agent]
     api_key = "<paste-your-api-key-here>"
     ```

   - **As workspace variables** (step 6), often more convenient for the user. You may set the plain model; the user
     sets the key:

     ```sh
     uv run dlthub variable set AGENT__MODEL --value 'anthropic:claude-sonnet-5' --plain --workspace
     uv run dlthub variable set AGENT__API_KEY --secret --workspace      # the user runs it and enters the key
     ```

   Other models and providers: "Model and credentials" in `advanced-patterns.md` of (`deploy-workspace`).
4. **STOP**: from now on every failure of a watched job starts an agent job run, which spends model tokens and
   budget. Say which jobs it watches and get a yes. Then deploy (`deploy-workspace`, steps 2 and 3).
5. Read a diagnosis with `uv run dlthub job runs result job_inspector` or `dlthub_get_job_run_result`. Report it as
   the agent's claim, not as a fact.

## 9. Report

Tell the user the environment and the workspace deployment, what you ran, which jobs it changed and what runs next:
"In `prod` (`ingest`): paused `load_commits` and `build_report`. `transform_commits` has no schedule and still
starts after a manual run of `load_commits`."

## Handovers

- A job run failed or hangs → (`debug-workspace-deployment`).
- What happened since yesterday → (`daily-workspace-health`).
- A change of the code, a trigger or an option of a job → (`define-and-debug-jobs-locally`), then
  (`deploy-workspace`).
- A bigger instance or a longer timeout → (`size-job-instance`).
