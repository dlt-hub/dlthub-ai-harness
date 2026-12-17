---
name: maintain-snowflake-jobs
description: "Use when a job on Snowflake failed, was cancelled or is slow, the user asks about job runs, logs, schedules or Snowflake tasks of the workspace, or wants to pause, resume, cancel or start a job, for the deployed jobs of an environment, their job runs and their secrets. Not for changing what a job does: fix the code, then deploy again (deploy-snowflake-workspace)."
argument-hint: "[job-or-run-id] [environment]"
---

# Daily maintenance of jobs on Snowflake

Each batch job is a Snowflake task. Each job run is a job service, and the dltHub app keeps the record of every job
run. The `dlthub snowflake` commands read all three, so start with them.

**Reference**: [job-runs.md](job-runs.md): how a job run runs and ends, pause, cancel, timeouts, cost and skipped
job runs · [snowflake-objects.md](snowflake-objects.md): what deploy creates, who reads what, and the SQL below the
commands

Parse `$ARGUMENTS`: a job or a dltHub Run ID, and the environment, both optional. A job is its name
(`load_github_actions`) or the last two parts of its job ref (`github_pipeline.load_github_actions`). For another
environment than the default one, name it on every call: (`add-environment-to-snowflake`) has the rule.

## Blockers

- **Every action needs a yes**: pause, resume, cancel, trigger, a secret wipe and a redeploy change what runs.
- **Never print a secret value**, and never read a secrets file. A job that prints a secret writes it to the event
  table of the account.
- **Change Snowflake tasks only with the commands and deploy.** Never `ALTER TASK` or drop objects by hand.

## 1. See the state

```sh
uv run dlthub snowflake job list
uv run dlthub snowflake job-runs list --job load_github_actions   # the latest job runs, newest first
```

The Snowflake MCP tools answer the same. Find the job run that the user means and take its **dltHub Run ID**. The
other commands take it, or a job for its latest job run. At `isolated`, nobody is told when a job fails: this list
is where the user sees it.

## 2. Read the job run and its logs

```sh
uv run dlthub snowflake job-runs info <run id>   # status, times, error, the Snowflake ids and Snowsight links
uv run dlthub snowflake logs <run id>            # -f follows a running job run
```

- The app keeps no log lines. `logs` reads the job service while it runs, then the log history of Snowflake: the
  event table has the lines a few minutes after the job run ends.
- `job-runs show <run id>` and `logs show <run id>` open Snowsight for the user.

## 3. Find the cause

Take the status, the error and the end of the log. [job-runs.md](job-runs.md) has what each end state means.

| What you see | Likely cause | Next |
|---|---|---|
| a Python traceback in the job code: source, schema, load errors | the pipeline | **rest-api-pipeline** → `debug-pipeline`, then redeploy |
| SQL errors in a transformation that ran locally on DuckDB | the SQL dialect | **transformations** → `debug-transformation` |
| a connect error or "insufficient privileges" on the destination | the data connection | (`setup-snowflake-data-connection`) |
| a Snowflake load error: quoted names, lost grants after a replace, `_DLT_LOAD_ID` cannot be added | loading into Snowflake | the known failures of (`setup-snowflake-destination`) |
| `__V_DOUBLE` columns, a text column that became a timestamp, too many nested tables | types that dlt took from the first values | (`troubleshoot-pipeline-run`) |
| a missing config or secret value | the secrets of the profile | `secrets list`, then (`setup-secrets`) and redeploy |
| a network error to a source host | egress | `job-instance.md` of (`deploy-snowflake-workspace`) |
| out of memory, killed | the size of the container | ask before a larger size: `job-instance.md` of (`deploy-snowflake-workspace`) |
| `cancelled` at the maximum run time | the timeout | ask before you raise `execute.timeout`: [job-runs.md](job-runs.md) |
| `skipped` | dltHub declined the job run | the reason in `job-runs info`: [job-runs.md](job-runs.md) |
| the Snowflake task run failed, and the app has no job run | the container failed before the runner registered one | [snowflake-objects.md](snowflake-objects.md) |
| a job is paused, and nobody paused it | Snowflake suspended its task after 10 failed runs in a row | fix the cause, then `job resume` |
| no job run starts: the level is above the maximum, the app has no link, or dltHub refused the key or did not answer | the admin's setup, or dltHub | `data-residency.md` of (`connect-to-dlthub`); the message for the admin: (`connect-to-dlthub`), step 1 |
| a command refuses the dltHub app: the app is too old | the app | the admin runs (`admin-upgrade-context-runner`) |
| a command refuses the dltHub app: the app is too new | `dlthub-snowflake` | `uv sync --upgrade-package dlthub-snowflake`, then the admin pushes its base image (`admin-upgrade-context-runner`) |
| no traces in dltHub at `observability` | the job services do not reach the data plane, and dlt logs no error | (`connect-to-dlthub`), step 5 |

## 4. Act

**STOP**: show the command and get a yes. [job-runs.md](job-runs.md) has what pause and cancel do.

```sh
uv run dlthub snowflake job pause <job>
uv run dlthub snowflake job resume <job>
uv run dlthub snowflake job cancel <job>          # every running job run of the job
uv run dlthub snowflake job-runs cancel <run id>  # one job run
uv run dlthub snowflake trigger <job>             # starts a deployed job and deploys nothing
```

- A selector names several jobs. List its matches first: `--dry-run` on `trigger` and `job cancel`, and `job list`
  before `job pause` and `job resume`, which have no dry run.
- `trigger` starts the deployed version of a job. A local change runs only after a deploy, or with `run`, which
  deploys first.

## 5. Fix and redeploy

After a code or settings fix, deploy again with (`deploy-snowflake-workspace`), steps 2 and 3. Then follow one job
run: `uv run dlthub snowflake run <job> -f`.

## 6. Secrets

```sh
uv run dlthub snowflake secrets list   # names only
```

To change a value, change the secrets file with (`setup-secrets`) and deploy again: no wipe needed.
`secrets wipe` drops pushed Snowflake secrets after it asks, and the next deploy pushes them again.

## 7. Report

Tell the user what happened, the cause, what you changed, and what to watch. Example: "`load_github_actions` failed
at 06:00 on a 401 from the GitHub API: the token expired. After the new token in `prod.secrets.toml` and a deploy,
the next job run completed in 3 min."

## Handovers

- What a job does must change → fix the code, then (`deploy-snowflake-workspace`).
- A job needs more memory, a GPU or egress → `job-instance.md` of (`deploy-snowflake-workspace`).
- Traces, intervals or freshness in dltHub → (`connect-to-dlthub`).
