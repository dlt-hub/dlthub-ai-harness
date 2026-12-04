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
- For a dbt step, `dlthub.dbt.run` (in `dlthub` 0.33.1a0, see (`create-dbt-models`) step 3): no docs page yet.
  Read its README in the installed package, `dlthub/dbt/README.md` under the `site-packages` of the workspace
  venv. TODO: link its docs page once it is published. Use only `dlthub.dbt.run`, never `dlt.dbt.package`, dlt's
  older way to run dbt that the dbt page of the dlt docs shows.

A chain has one job for each step: an ingestion job, then one job for each transformation. Each job has its own
pipeline and its own dataset. Freshness checks connect the jobs: a job runs only on data that the job before it
finished, a failed check stops everything behind it, and a refresh of the first job reloads the whole chain.

A step runs `@dlt.hub.transformation` functions or a dbt project with `dlthub.dbt.run`. A chain can mix both. Find
the engine of each step in its code first, and ask the user only when the code leaves it unclear.

The docs page has the full example. This skill says what to decide and what to check.

**Requires:** the transformations run ((`create-transformation`)) and are incremental
((`create-incremental-transformation`)).

**A dbt step requires:** the models run with `dlthub.dbt.run` and were validated ((`create-dbt-models`), or
(`connect-dbt-project`) for an existing dbt project). Table and view models rebuild in every job run. Incremental and microbatch models are
  the user's choice in the project: this skill gives them the interval and the refresh.

## Blockers

- **A refresh run drops or truncates data** in every job of the chain that sets `auto_refresh_pipeline_mode`.
  Name the jobs and get a yes.
- **A refresh run of a dbt job rebuilds** its incremental and microbatch models from `interval.start` (step 5).
  Name the models and get a yes.
- **The dbt tests of a project do not run in a job.** `dlthub.dbt.run` runs `dbt deps`, `dbt seed` and `dbt run`
  only: declared tests block nothing, and snapshots are not built. Block bad data with step 4.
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

**A dbt step** is one dbt project, one pipeline and one job, named like its pipeline:

```python
marts_pipeline = dlt.pipeline(
    "transform_actions_marts", destination="warehouse", dataset_name="github_actions_marts"
)
```

- `dlthub.dbt.run` reports the run as a run of this pipeline. dbt writes the models into its dataset and runs with
  the credentials of its destination: no `profiles.yml`.
- **The models read the dataset of the step before it**: `source_dataset=ingest_pipeline.dataset()`, on the same
  named destination. dbt gets its name as the `source_dataset_name` var.
- **A step after a dbt step reads the models** with
  `dlt.dataset("warehouse", "github_actions_marts", schema="dbt_<project name>")`: the runner stores the schema of
  the models in their dataset under that name.
- **A project that reads several datasets** has one var per source schema, with the old name as the default.
  `dlthub.dbt.run` has no argument for dbt vars: set them in `.dlt/config.toml` under `[dbt_package_runner]` as
  `package_additional_vars = { hubspot_dataset = "hubspot_raw" }`. Never name a var `source_dataset_name`,
  `destination_dataset_name` or `load_id`: the runner sets them.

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

**A dbt job** joins the chain the same way, and passes its window and its refresh to the runner:

```python
import dlthub.dbt


@run.pipeline(
    marts_pipeline,
    trigger=run.trigger.schedule(HOURLY),
    interval={"start": EPOCH},
    freshness=[load_github_actions.is_fresh],
)
def transform_actions_marts(run_context: TJobRunContext) -> None:
    dlthub.dbt.run(
        marts_pipeline,
        project_dir="dbt_github_actions",
        source_dataset=ingest_pipeline.dataset(),
        interval=dlt.current.interval(),
        # the runner does not read the refresh signal: see step 5
        run_params=["--full-refresh"] if run_context["refresh"] else [],
        count_rows=True,
    )
```

- **`interval=dlt.current.interval()`** goes to the microbatch models as `--event-time-start` and
  `--event-time-end`, so they process the window of the job. The runner does not read the interval itself. Other
  models ignore it.
- **Keep `raise_on_error` on** (the default): a failed dbt run fails the job run, the job is not fresh, and every
  job behind it waits.
- **`run_params` in the code wins over `[dbt_job.<pipeline>]`** in the config. Keep a fixed `--select` there, and
  never a fixed `--full-refresh`.
- **The runner's README chains with `trigger=<job>.success`.** That is a single follow-up job
  ((`define-and-debug-jobs-locally`)), not a chain: it has no window (`dlt.current.interval()` gives microbatch
  models at most one second) and gets no refresh. It fits only a project of table and view models that never
  backfills.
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

**A dbt job** has no transformation to declare checks on, and its dbt tests do not run. Run the checks that the
jobs behind it need in the job, after `dlthub.dbt.run`: the key of each mart, and the foreign keys that a rollup
joins on.

```python
    dlthub.dbt.run(marts_pipeline, ...)
    print(
        dq.run(
            marts_pipeline,
            checks={"fct_job_costs": [dq.checks.is_primary_key("job_id")]},
            raise_on_failed_checks=True,
        )
    )
```

`dq.run` reads the models through the schema that the runner stored. TODO: replace these checks with dbt's tests
when the runner runs them.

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

**A dbt job** does not reload by itself: `dlthub.dbt.run` ignores the refresh signal. Map it to `--full-refresh`
(step 2):

| Model | In a refresh run |
|---|---|
| table, view | rebuilt, as in every job run |
| incremental | rebuilt from its source tables |
| microbatch | rebuilt over the window of the refresh run, from `interval.start`, batch by batch |
| seed | loaded again, as in every job run |
| snapshot | not built: the runner does not run snapshots |

- An incremental model with `on_schema_change: fail` fails the job when its columns change. A refresh run of the
  job rebuilds it. The other fixes, with what each one loses, are in (`debug-dbt-run`), section 5.
- What `auto_refresh_pipeline_mode` does to the pipeline of a dbt job is not known: say so to the user. TODO:
  verify on a deployed chain.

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

**A dbt job** prints the trace of the run: status, time and rows per model.

- **Rows are empty** for most models: the adapter counts only tables and incremental models on Postgres and
  BigQuery, and incremental models on Snowflake. `count_rows=True` counts the other tables and incremental models
  (their size after the run, not the rows written), `count_views=True` also the views. Check the counts in the
  dataset with `dlt.dataset()`.
- **dbt's own output is not printed** at `log_level` WARNING or above.
- **Run the second window too.** Incremental models take their merge path only from the second run on, and
  microbatch models process only the window that `--start` and `--end` give.
- **The newest `load_id` in `_dlt_loads`** of the models' dataset equals `_dlt_load_id` of the models that the run
  built: the run completed.
- A failed dbt job ends the local run with the runner's error (`DBTProcessingError` and others): use
  (`debug-dbt-run`).

Done when the datasets hold what two windows and one refresh should give. Freshness, the catch-up and the
cascade can only be seen in a deployment.

## Handovers

- The cursor, the range and the write disposition of a transformation → (`create-incremental-transformation`).
- The models, sources and tests of a dbt project → (`create-dbt-models`).
- A job, its triggers and a failed local run → (`define-and-debug-jobs-locally`).
- A deployment, a remote run or a schedule → (`prepare-deployment`): it hands over to the platform toolkit.
