---
name: run-transformations-in-jobs
description: "Use when transformations or dbt models should run as jobs after their ingestion: a transformation or a dbt project (dlthub.dbt.run) that waits for fresh data, a check that stops the jobs behind it, a refresh or backfill of the chain, the interval of microbatch models, for a chain of jobs, one pipeline and dataset per step, connected with freshness checks. Not for the incremental (create-incremental-transformation), writing dbt models (create-dbt-models), a dbt project that does not run with dlthub.dbt.run yet (connect-dbt-project) or one job and its triggers (define-and-debug-jobs-locally)."
argument-hint: "[first-job]"
---

# Run transformations in jobs

**Read first**
- The worked example, GitHub Actions costs in three datasets: https://dlthub.com/docs/hub/transformations/run-in-jobs.md
- Freshness checks: https://dlthub.com/docs/hub/pipeline-operations/triggers.md#freshness-checks
- The refresh cascade: https://dlthub.com/docs/hub/pipeline-operations/triggers.md#refresh-cascade

A chain has one job for each step: an ingestion job, then one job for each transformation. Each job has its own
pipeline and its own dataset. Freshness checks connect the jobs: a job runs only on data that the job before it
finished, a failed check stops everything behind it, and a refresh of the first job reloads the whole chain.

A step runs `@dlt.hub.transformation` functions or a dbt project with `dlthub.dbt.run`, and a chain can mix both.
Find the engine of each step in its code first, and ask the user only when the code leaves it unclear. **For a dbt
step, also read [dbt-jobs.md](dbt-jobs.md)**: it adds to steps 1, 2, 4, 5 and 6.

The docs page has the full example. This skill says what to decide and what to check.

**Requires**
- A transformation step: it runs ((`create-transformation`)) and is incremental
  ((`create-incremental-transformation`)).
- A dbt step: the models run with `dlthub.dbt.run` and were validated ((`create-dbt-models`), or
  (`connect-dbt-project`) for an existing dbt project).

## Blockers

- **A refresh run drops or truncates data** in every job of the chain that sets `auto_refresh_pipeline_mode`.
  Name the jobs and get a yes.
- **A refresh run of a dbt job rebuilds** its incremental and microbatch models from `interval.start` ([dbt-jobs.md](dbt-jobs.md), step 5).
  Name the models and get a yes.
- **The dbt tests of a project do not run in a job.** `dlthub.dbt.run` runs `dbt deps`, `dbt seed` and `dbt run`
  only: declared tests block nothing, and snapshots are not built. Block bad data with step 4 of [dbt-jobs.md](dbt-jobs.md).
- **A local run is one job.** `dlthub local run` checks no freshness, starts no job behind it and passes no
  refresh on. The chain works as a chain only when it is deployed: that is the work of the installed platform
  toolkit, which also says what its platform supports. Start it with (`prepare-deployment`).

## 1. Give each step its own job, pipeline and dataset

```python
ingest_pipeline = dlt.pipeline(
    "ingest_github_actions", destination="warehouse", dataset_name="github_actions"
)
costs_pipeline = dlt.pipeline(
    "transform_actions_costs", destination="warehouse", dataset_name="github_actions_costs"
)
daily_pipeline = dlt.pipeline(
    "transform_daily_costs", destination="warehouse", dataset_name="github_actions_reports"
)
```

- **One named destination for all pipelines.** The datasets are then at one data location, and dlt runs each
  transformation as SQL in the destination.
- **A transformation reads the dataset of the pipeline before it**:
  `costs_pipeline.run(costed_jobs(ingest_pipeline.dataset()))`. Create the pipelines at the module level, so every
  job can use them.
- **A job with one pipeline** is a `@run.pipeline` job: a refresh then reloads this step and no other.

## 2. Connect the jobs with freshness checks

```python
EPOCH = "2026-11-01T00:00:00+00:00"     # start of the range of every job
HOURLY = "0 * * * *"


@run.pipeline(ingest_pipeline, trigger=run.trigger.schedule(HOURLY), interval={"start": EPOCH})
def load_github_actions(run_context: TJobRunContext) -> None:
    ...


@run.pipeline(
    costs_pipeline,
    trigger=run.trigger.schedule(HOURLY),
    interval={"start": EPOCH},
    freshness=[load_github_actions.is_fresh],
)
def transform_actions_costs() -> None:
    costs_pipeline.run(costed_jobs(ingest_pipeline.dataset()))
```

- **Every job gets the same schedule and the same `interval`**, so the windows of all jobs have the same bounds.
  `incremental_mode = "interval"` under `[jobs]` in `.dlt/config.toml` gives each window to the incrementals.
- **Each transformation job declares `freshness` on the job before it.** The rollup job declares it on the
  transformation job, not on the ingestion job.
- **Do not chain with a follow-up trigger** (`trigger=<job>.success`) here: such a job gets no window of its own
  and no refresh.
- **A rollup widens its window** before it runs its transformation:
  `dlt.current.interval.apply_full_days().apply_lag("0 0 * * *", count=3)`.

- **Freshness waits for a job that runs on a schedule.** A job that an event starts counts as fresh after any
  earlier success.

## 3. Know when a job starts

| What happens | What the scheduler does |
|---|---|
| the job before it completes a job run | it starts the job at once, when the job is ready: it has a window to process or it is stale, and it is not paused. The job run shows the schedule of the job as its trigger |
| a tick of the job while the job before it is running, failed or behind | the start is skipped. No job run is recorded |
| the job before it is fresh again | one job run covers the whole range that was missed |
| the first job run of a job | `refresh` is true, and the window starts at `interval.start` |

So after a failure you fix the job that failed. The jobs behind it catch up by themselves.

## 4. Block bad data

Declare the checks of a step on its transformation, and run them in its job after `pipeline.run`, with
`raise_on_failed_checks=True`:

```python
from dlt.hub import data_quality as dq


@dq.with_checks(
    dq.checks.is_primary_key("id"),
    dq.checks.case("estimated_cost >= 0", name="cost_not_negative"),
)
@dlt.hub.transformation(name="costed_jobs", write_disposition="append", primary_key="id")
def costed_jobs(dataset: dlt.Dataset) -> Any: ...


def transform_actions_costs() -> None:
    costs_pipeline.run(costed_jobs(ingest_pipeline.dataset()))
    # a failed check raises: the rollup waits until this job is fresh again
    print(dq.run(costs_pipeline, raise_on_failed_checks=True))
```

- `dq.run` reads the declared checks from the schema of the pipeline. A check for this job only goes into
  `checks={"<table>": [...]}` of the same call.
- A failed check raises `DataQualityChecksFailed`. The job run fails, the job is not fresh, and every job behind
  it waits.
- **The data of the failed job run stays at the destination.** The check stops the jobs behind it, it does not
  roll back. The next job run of the failed job gets the failed window again, together with the new one.
- Which checks to declare, and how to read a failed one, is the work of the **data-quality** toolkit.

## 5. Refresh and backfill the chain

**Turn on the reload once**, in `.dlt/config.toml`. Without it a refresh run only sets `run_context["refresh"]`:

```toml
[jobs]
auto_refresh_pipeline_mode = "drop_sources"
```

**Refresh the first job** of the deployed chain: `job run <first job> --refresh`. Then:

| Job | What it gets |
|---|---|
| the job that you refresh | a job run with `refresh` true and one window from `interval.start` to the last tick |
| each job with a freshness check on it, down the chain | starts when the job before it completes its refresh run, with `refresh` true and the same full window |
| a job with `refresh_propagation="block"` | no refresh, and nothing behind it |
| a job that only follows with `.success` | starts, but with `refresh` false: it reloads nothing |

- **A backfill is a refresh.** Every job processes its whole range in one job run. To make a first backfill
  shorter on this machine, a job narrows its window in a refresh run:
  `dlt.current.interval.update(start=...)`.
- **To reload one step and all behind it**, refresh that job, not the first one.

**STOP**: name the jobs that the refresh reaches and what each one drops, and the dbt models that it rebuilds. Get
an explicit yes.

## 6. Test the chain on this machine

Run the jobs in the order of the chain, each with the same window:

```sh
uv run dlthub local run load_github_actions --start 2026-11-01T00:00:00Z --end 2026-11-02T00:00:00Z
uv run dlthub local run transform_actions_costs --start 2026-11-01T00:00:00Z --end 2026-11-02T00:00:00Z
uv run dlthub local run transform_daily_costs --start 2026-11-01T00:00:00Z --end 2026-11-02T00:00:00Z
```

- Check the row counts of each dataset after each job with `get_row_counts`.
- Then the next window for each job, and after a yes `--refresh` for each job: no row is double, and none is
  missing.
- A check that fails ends the local run with exit code `1`.

Done when the datasets hold what two windows and one refresh should give. Freshness, the catch-up and the
cascade can only be seen in a deployment.

## Handovers

- The cursor, the range and the write disposition of a transformation → (`create-incremental-transformation`).
- The models, sources and tests of a dbt project → (`create-dbt-models`).
- A job, its triggers and a failed local run → (`define-and-debug-jobs-locally`).
- A deployment, a remote run or a schedule → (`prepare-deployment`): it hands over to the platform toolkit.
