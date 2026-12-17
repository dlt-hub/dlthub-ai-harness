---
name: connect-to-dlthub
description: "Use when the user wants dltHub orchestration or observability for jobs on Snowflake: data residency control_plane or observability, intervals, freshness, skipped job runs, traces, lineage, the dltHub organization, workspace ids, the dltHub web app or the status page of the dltHub app, or what leaves Snowflake. Sets the level of each environment and checks the link. Not for the admin's link and maximum (admin-link-and-set-data-residency)."
argument-hint: "[environment] [level]"
---

# Connect the jobs on Snowflake to dltHub

The dltHub app in the Snowflake account links the jobs to a dltHub organization. The **data residency** level of
each environment of the workspace decides what leaves Snowflake and what dltHub gives back. The compute, the data,
the code and the logs stay in the account at every level.

**Reference**: [data-residency.md](data-residency.md): the levels, what dlt sends, depending on dltHub, when a level
takes effect, who decides what and where to see it ·
[Regions and data residency](https://dlthub.com/docs/hub/platform-capabilities/regions.md) ·
[Triggers](https://dlthub.com/docs/hub/pipeline-operations/triggers.md)

Parse `$ARGUMENTS`: the environment and the level, both optional. For another environment than the default one,
name it on every call: (`add-environment-to-snowflake`) has the rule.

## Blockers

- **A higher level lets more leave the account.** Never raise it without the user's explicit yes, one environment
  at a time.
- **The link and the maximum are the admin's.** The user cannot change them, and nothing in the workspace works
  around them: step 1.
- **The workspace deploys already** at `isolated` (`deploy-snowflake-workspace`). Raise the level after that.

## 1. Check the link

```sh
uv run dlthub snowflake info   # the organization that the app links
```

Two things block a higher level, and both are the admin's: the app links no organization, or the level is more than
the maximum of the app. `info` does not show the maximum: ask the user or their admin. When either blocks, write the
user a message for their admin with the account, the app, the environment and the level the user wants. The admin
runs (`admin-link-and-set-data-residency`) in their own session.

## 2. Pick the level

Show the user the levels of [data-residency.md](data-residency.md): what leaves Snowflake and what dltHub gives at
`isolated`, `control_plane` and `observability`. Show the two costs too:
- from `control_plane` up, a job run starts only when dltHub answers;
- at `observability`, exception messages and job results hold whatever the job code puts in them.

Each environment has its own level. A development environment can run at `observability` while `prod` stays
`isolated`.

**STOP**: get an explicit yes for the level of each environment.

## 3. Set the level and deploy

The level is `data_residency` in `[snowflake.deploy]`, in the config of the write profile of the environment, for
example `.dlt/prod.config.toml` for `prod` or `.dlt/ci-write.config.toml` for `ci`:

```toml
[snowflake.deploy]
data_residency = "control_plane"   # isolated (the default), control_plane or observability
```

The new level takes effect at the next command that connects the workspace, a dry run included: from then on every
job run starts at it. So run (`deploy-snowflake-workspace`), steps 2 and 3, in one go: the dry run, the yes, and the
deploy right after it. A deploy that stops on the link, the maximum or the data plane integration needs the admin:
step 1. Commit `.dlt/config.toml` when the deploy changed it.

Done when the deploy ended without an error.

## 4. Check the orchestration, from `control_plane` up

- **Intervals and freshness.** dltHub gives each job run its interval and checks the freshness of its upstream
  jobs. A job declares them in code, as on the dltHub platform:
  [scheduler-driven intervals](https://dlthub.com/docs/hub/pipeline-operations/triggers.md#scheduler-driven-intervals),
  [freshness checks](https://dlthub.com/docs/hub/pipeline-operations/triggers.md#freshness-checks). A job that
  wraps its pipeline runs in `dlthub_snowflake.current.task_interval()` can keep it: the interval of dltHub wins.
- **The schedules stay Snowflake tasks.** dltHub can decline a job run that does not need to run now. The job run is
  `skipped`, with the reason, and starts no follow-ups: `job-runs.md` of (`maintain-snowflake-jobs`).

Done when the next job run shows in dltHub with the same dltHub Run ID as `uv run dlthub snowflake job-runs list`.

## 5. Check the observability, at `observability`

Every job service gets the data plane integration of the environment, and dlt sends the traces, the schemas and the
job results of each job run to the data plane. Telemetry that does not reach it fails silently
([data-residency.md](data-residency.md)). When a job run shows no traces in dltHub, ask the admin to check the data
plane integration of the environment and its grant to the deploying role (`admin-add-environment-and-grants`).

Done when the next job run shows its traces in dltHub.

## 6. See it in dltHub

Show the user where to see the job runs: the dltHub web app and the status page of the app in Snowsight
([data-residency.md](data-residency.md), Where to see it). At `observability`, the pipeline runs show their traces,
and the datasets their schemas and lineage. The lineage view is not on in every workspace yet.

## Handovers

- The link or the maximum is missing → the admin runs (`admin-link-and-set-data-residency`).
- A skipped, failed or slow job run, its task and its logs → (`maintain-snowflake-jobs`).
- Freshness at `isolated`, or a new trigger → (`deploy-snowflake-workspace`), step 1.
