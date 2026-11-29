# Deploy to the dltHub platform

The platform toolkit of this workspace is `dlthub-platform`: the local workspace is connected to a remote workspace on
the dltHub platform, and each environment has a workspace deployment of its own there.

- A request to deploy, run remotely, schedule or serve jobs goes to the skills below, not to `dlthub-router`.
  Install nothing for it.
- The platform commands that other skills write without a prefix (`deploy`, `job run`, `job logs`) are `dlthub`
  commands: `uv run dlthub deploy`, `uv run dlthub job logs`.
- `.dlthub/platform/` belongs to this toolkit. Nothing is kept there yet.

## One environment at a time
- Every remote command and `dlthub_*` tool works with one environment: the one named with `--environment` or the
  `environment` argument, else the environment of the active profile when that profile is a remote one, else `prod`.
- **Know it before you act.** `uv run dlthub profile list` shows the active profile and, for each environment, its
  workspace deployment (`remote workspace <name>`) or `not connected`.
- **Say it.** Name the environment and its workspace deployment in every plan and every report.
- **Run no remote command in an environment that is not connected.** The command picks or creates a remote workspace
  by itself. Connect it first (`setup-remote-workspace`).

## Workflow Entry
**ALWAYS** start with (`prepare-deployment`).

## Core workflow
1. (`prepare-deployment`)
2. (`setup-remote-workspace`)
3. (`deploy-workspace`)
4. (`maintain-dlthub-jobs`)

## Extend and harden
(`schedule-batch-jobs`), (`serve-data-apps`), (`add-environment-to-dlthub`), (`debug-workspace-deployment`),
(`daily-workspace-health`), (`new-pipeline-health`), (`size-job-instance`), (`create-background-agent`)

- (`job-inspector`) is a background agent that diagnoses the failed job runs of deployed jobs. Switch it on with
  (`maintain-dlthub-jobs`).
- A pipeline that runs on the platform has stale local state: restore it before you read its state or data ("Access
  production data" in (`debug-workspace-deployment`)).

## Ask first
Instance size, timeout and trigger cadence spend the run-time budget of the organization on every job run. Never
add or change one without the user's explicit yes: one job at a time, in a deployment of its own.

## Handover to other toolkits

### Incoming (to dlthub-platform)

- From **data-exploration** — the notebook file exists: serve it as a data app (`serve-data-apps`).
- From **data-quality** — the deployment target is known: the pipeline script that calls `dq.run` after its load, or
  the data quality script that `run-data-quality` wrote. Deploy it with (`deploy-workspace`).
- From **performance** — the bottleneck is diagnosed and the runner is the ceiling: (`size-job-instance`), with the
  user's explicit yes.
