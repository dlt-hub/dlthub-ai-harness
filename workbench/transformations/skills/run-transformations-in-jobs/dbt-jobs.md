# dbt steps in a chain

What a dbt step adds to the steps of (`run-transformations-in-jobs`). Follow `SKILL.md` for the chain, and this file
at the same step for each dbt step.

**Read first**
- `dlthub.dbt.run` is in `dlthub` 0.33.1 and later, see (`create-dbt-models`) step 3. It has no docs page yet: read its
  README in the installed package, `dlthub/dbt/README.md` under the `site-packages` of the workspace venv.
  <!-- TODO: link its docs page once it is published. -->
- Use only `dlthub.dbt.run`, never `dlt.dbt.package`, dlt's older way to run dbt that the dbt page of the dlt docs
  shows.

Table and view models rebuild in every job run. Incremental and microbatch models are the user's choice in the
project, written with (`create-incremental-dbt-models`): the job gives them the interval and the refresh.

## Step 1: pipeline and dataset of a dbt step

A dbt step is one dbt project, one pipeline and one job, named like its pipeline:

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

## Step 2: connect a dbt job

A dbt job joins the chain like any other job, and passes its window and its refresh to the runner:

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
- **Rows that arrive late** (after the window of their `event_time` has run) are missed by microbatch models, and
  dbt's `lookback` does not help: it has no effect when the interval is passed. Only when the source has such rows,
  start the window earlier. Each run then rebuilds the extra batches too:

  ```python
  start, end = dlt.current.interval()
  dlthub.dbt.run(..., interval=(start - timedelta(days=1), end))
  ```
- **Keep `raise_on_error` on** (the default): a failed dbt run fails the job run, the job is not fresh, and every
  job behind it waits.
- **`run_params` in the code wins over `[dbt_job.<pipeline>]`** in the config. Keep a fixed `--select` there, and
  never a fixed `--full-refresh`.
- **The runner's README chains with `trigger=<job>.success`.** That is a single follow-up job
  ((`define-and-debug-jobs-locally`)), not a chain: it has no window (`dlt.current.interval()` gives microbatch
  models at most one second) and gets no refresh. It fits only a project of table and view models that never
  backfills.

## Step 4: block bad data after a dbt run

A dbt job has no transformation to declare checks on, and its dbt tests do not run. Run the checks that the jobs
behind it need in the job, after `dlthub.dbt.run`: the key of each mart, and the foreign keys that a rollup joins
on.

```python
    dlthub.dbt.run(marts_pipeline, ...)
    marts = dlt.dataset("warehouse", "github_actions_marts", schema="dbt_<project name>")
    print(
        dq.run(
            marts,
            checks={"fct_job_costs": [dq.checks.is_primary_key("job_id")]},
            raise_on_failed_checks=True,
        )
    )
```

`dq.run` reads the models through the schema that the runner stored, so pass it the dataset with that schema,
not `marts_pipeline`. The pipeline of a dbt job has no schema of its own: from the second job run, `dq.run` on it
finds no tables and the job fails. <!-- TODO: replace these checks with dbt's tests when the runner runs them. -->

## Step 5: refresh a dbt job

A dbt job does not reload by itself: `dlthub.dbt.run` ignores the refresh signal. Map it to `--full-refresh`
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
- What `auto_refresh_pipeline_mode` does to the pipeline of a dbt job is not known: say so to the user. <!-- TODO:
  verify on a deployed chain. -->

## Step 6: test a dbt job on this machine

A dbt job prints the trace of the run: status, time and rows per model.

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
