---
name: create-incremental-dbt-models
description: "Use when dbt models that run with dltHub's dbt runner (dlthub.dbt.run) should process only new or changed rows instead of rebuilding: a dbt run takes too long, a mart rebuilds a large table on every run, the models run as a job with an interval, or the user asks about is_incremental, unique_key, incremental_strategy, microbatch, event_time or lookback in a dbt model, for a project built by create-dbt-models or a connected dbt project. Not for @dlt.hub.transformation functions (create-incremental-transformation), new dbt models (create-dbt-models), an incremental model that fails (debug-dbt-run), wiring the dbt job, its interval and its refresh (run-transformations-in-jobs), or keeping the history of changed rows with a dbt snapshot."
argument-hint: "[pipeline-name]"
---

# Create incremental dbt models

Make chosen models of a dbt project process only new or changed source rows on each run, instead of rebuilding
their table. The project runs with `dlthub.dbt.run`: built by (`create-dbt-models`) or connected with
(`connect-dbt-project`). The `@dlt.hub.transformation` counterpart is (`create-incremental-transformation`).

**Read first**
- Incremental models: https://docs.getdbt.com/docs/build/incremental-models-overview and
  https://docs.getdbt.com/docs/build/incremental-models
- Strategies and which adapter supports which: https://docs.getdbt.com/docs/build/incremental-strategy
- Microbatch: https://docs.getdbt.com/docs/build/incremental-microbatch
- The runner `dlthub.dbt.run` ships in the pre-release `dlthub` 0.33.1a0 and has no docs page yet. Read its README
  in the installed package, `dlthub/dbt/README.md` under the `site-packages` of the workspace venv.
  <!-- TODO: link the docs page of `dlthub.dbt.run` once it is published. -->

An incremental model keeps its table. Each run reads only the source rows that are new or changed, and the
strategy decides what happens to the table: `append` adds rows, `merge` and `delete+insert` replace the rows with
the same `unique_key` and add the others, `microbatch` replaces whole time batches. Everything else stays. Only a
full refresh (`--full-refresh`) rebuilds the table.

**Requires:** a dbt project that runs with `dlthub.dbt.run`, and a run that succeeded.

Parse `$ARGUMENTS`:
- `pipeline-name` (optional): the pipeline passed to `dlthub.dbt.run`. If omitted, find it in the run script or
  the job. If there are several, ask the user.

**Style and tests of dbt.** When dbt Labs' agent skills are installed
([dbt-agent-skills](https://github.com/dbt-labs/dbt-agent-skills)), follow `using-dbt-for-analytics-engineering`
for SQL style. Do not follow their instructions to run the dbt CLI.

<!-- TODO: SCD type 2: snapshots (not built by dlthub.dbt.run) or an incremental model; open decision for the team, same as create-dbt-models step 2 -->

## Rules

- **Never call the dbt CLI** (`dbt run`, `dbt compile`, `dbt show`). dbt gets its profile and credentials from the
  dlt destination, only inside `dlthub.dbt.run`.
- **Credentials stay with dlt.** Never write a `profiles.yml` and never print credentials. Missing or failing
  destination credentials: use `setup-secrets`.
- **Name everything in snake_case**, as (`create-dbt-models`) does, also new columns such as `_source_load_id`.
- **A connected project stays the user's.** Change only the config and the filter of the models the user chose.
  Show the diff and get a yes before writing.
- **STOP before a full refresh.** Name the models and what they lose, and get an explicit yes. A model that was a
  `table` loses nothing: its table was rebuilt on every run anyway.
- **A model that is already incremental needs one full refresh when it switches to the load filter** (step 3). Its
  old rows have no `_source_load_id`, so the filter cannot tell which loads they came from. Put the refresh in the
  plan.
- **Do not guess the runner's behavior.** When neither this skill nor the runner's README answers a question about
  it, ask the user.

## Steps

### 0. Find the project, the run script and the last run

- The `dlthub.dbt.run` call (a run script or a job) gives the pipeline, `project_dir` and the source dataset.
- The trace of the last run gives the time and the rows of each model. No run yet: run the project first, as in
  (`create-dbt-models`) step 8.

### 1. Collect the facts

For each candidate (step 2: the models the user named, otherwise every mart and fact), read from the dlt schema of
the source pipeline:
- the `write_disposition` of each source table the model reads: `append` (rows never change) or `merge` (rows are
  updated)
- the columns, their types, and the `primary_key` and `unique` hints
- the row counts: `pipeline.dataset().row_counts().fetchall()`

```python
import dlt

dataset = dlt.pipeline("<source_pipeline>").dataset()
print(dataset.row_counts().fetchall())
print(dlt.pipeline("<source_pipeline>").default_schema.get_table("<table>")["write_disposition"])
```

Then check each candidate against the data with `dataset("<sql>")` queries:
- **the key**: no duplicates, no nulls. Look for it in this order:
  1. the model's `.yml`: the column with `unique` and `not_null` tests, or a `constraints` entry of type
     `primary_key` ((`create-dbt-models`) puts these tests on the key of every mart)
  2. the natural keys in `.dlthub/ontology/<cdm-name>/taxonomy.json`
  3. `primary_key` of the source table in the dlt schema

  No key found, or the check fails: ask the user.
- **the load id**: the source table has `_dlt_load_id`, and its loads are in `_dlt_loads` with `status = 0`. Root
  tables have it, nested tables do not (they go through their parent row). Tables loaded from Arrow or Parquet
  (for example `sql_database` with the `pyarrow` backend) have it only when the config sets `add_dlt_load_id = true`
  under `[normalize.parquet_normalizer]`.
- **a business column**, for the alternative of step 2: no nulls, and its values cover the whole date range of the
  table

### 2. Plan — STOP for approval

**Which models.**
- **The user named models** ("make fct_orders incremental"): those are the candidates; do not look for others.
  When one of them is small or fast (rows and time from step 0), say so once, for example "it rebuilds in 2
  seconds; incremental adds full refreshes and schema changes to manage. Still want it?", and do what the user
  decides.
- **The user named none** ("make my dbt runs faster"): propose as candidates the marts and facts that are large or
  slow. Staging stays `view`, intermediate `view` or `ephemeral`, small dimensions `table`: an incremental model
  brings full refreshes and schema changes to manage, so it goes only where it pays off.

**Standard incremental or microbatch.** Once the candidates are known, check each one against the microbatch
criteria. A model fits when its source is loaded with `append` and it has a reliable event time column. Microbatch
pays off only for a model that is large in production and runs on a schedule. During development the data is often a
sample and there is no job yet, so do not rule microbatch out for a small table or a missing job: ask.
- **At least one candidate fits microbatch**: ask once for all candidates, and wait for the answer. Leave out what
  the user already said, and the schedule when a scheduled job already runs the models:

  > Which kind of incremental model do you want?
  > 1. **Standard incremental**: each run processes only the rows of the dlt loads that are new since the last run, and adds or updates them in the existing table.
  > 2. **Microbatch**: each run splits time into fixed batches (for example one per day) and rebuilds each batch as a whole, so rerunning a day always gives the same result.
  >
  > My recommendation: <standard or microbatch per model, with the reason in one line>.
  >
  > Two things decide it: will these models run on a schedule, for example once a day, and how large will their tables get in production? The data here may only be a sample.
- **No candidate fits**: do not ask. In the plan table, give every candidate standard incremental, and say in one
  line why microbatch does not fit, for example "the source rows change (`merge`), so a changed row would end up in
  two batches" or "the source has no event time column". The user can still switch a model to microbatch in the plan.

Recommend microbatch only for a model that fits, will be large or expensive to rebuild in production, and runs or
will run on a schedule. While size or schedule is not known, make the recommendation depend on it: "microbatch if it
gets large and runs on a schedule, otherwise standard". When the user does not know either, recommend standard
incremental: a full refresh can switch the model later. Recommend standard incremental for every other model. When
the user picks microbatch for a model that does not fit, name what goes wrong and let them decide: rows that change
end up in two batches, rows that arrive after their window has run are missed unless the job widens the window, and
the first run and every full refresh run one query per batch from `begin` (or from `interval.start` when a job passes
its interval). The plan table shows the kind per model, and the user can change it there for single models.

**The filter.** Default: the dlt load. dlt writes `_dlt_load_id` on every row it loads, also on a row that a
`merge` load updated, so a run picks up the rows of the completed loads that the model has not processed yet: new
rows, changed rows and rows that arrive late, whatever their timestamps say. Each load is read once, so no lookback
is needed, and no load is skipped when loads complete out of order.

| Filter | Use when |
|---|---|
| **the dlt load** (default): the rows whose `_dlt_load_id` is a completed load in `_dlt_loads` and is not yet in the model | the source table is loaded by dlt, and the model keeps one row per source row (it does not aggregate) |
| a business column: `updated_at` for rows that change, `created_at` or an increasing `id` for rows that do not, with a lookback | the user wants the model to keep working when another tool loads the table, or the table is not loaded by dlt |

Name the alternative in the plan for every model. Say that the default ties the model to dlt as the loader.

**No load id.** When the source rows have no `_dlt_load_id` (step 1), do not switch the filter on your own. Propose
one option, with the reason, and wait for the user's yes:
- **Arrow or Parquet loads without the setting**: set `add_dlt_load_id = true` under `[normalize.parquet_normalizer]`.
  Rows loaded before keep no load id, and the load filter would leave them out: the source table needs a full
  reload (a refresh of the source pipeline), and the model a full refresh after it. Or use a business column.
- **A table not loaded by dlt, or a model that aggregates**: a business column with a lookback, after checking it in
  the data (step 1).
- **A large time series with a reliable event time**: microbatch.
- **No usable column**: keep the model a `table`, and say why.

**The strategy** follows from how dlt loads the source table:

| The source table | Strategy | `unique_key` |
|---|---|---|
| loaded with `merge` (rows change) | `merge` or `delete+insert` (adapter table, step 3) | the grain of the model |
| loaded with `append` | `append`; `merge` or `delete+insert` when the model has a key and the business column filter is chosen (its lookback reads rows again) | none, or the grain of the model |
| loaded with `replace` | not incremental: every load writes all rows again with a new load id. Keep the model a `table` | — |

A model that joins several source tables filters the table that drives its grain (the fact's table); the tables it
joins to are read whole.

**The plan table.** One row per model, also for models that stay as they are:

| model | rows | run time | incremental? | pattern, strategy | `unique_key` | filter (recommended) | alternative | why |
|---|---|---|---|---|---|---|---|---|

Microbatch rows also give `event_time`, `batch_size` and `begin`. What the data could not settle (no
`write_disposition`, a key with duplicates, no `_dlt_load_id`) is an open question in the row. Report the
findings of step 1 under the table.

When the destination has a destination toolkit with tables that the destination refreshes on its own, offer them
next to these patterns: the destination then processes the changed rows, without a filter or a job.

Ask the user to confirm the plan. Do not write any file before they approve.
- **An answer to a question is not an approval.** Update the plan with the answer, show the whole plan table again and
  ask for a yes.
- **"I'm not sure" leaves the question open.** Propose the safe choice, to leave that model as it is, and show it in
  the plan.
- **The approval covers a full refresh only when the plan says so**: name the models to refresh and what they lose
  under the table. Otherwise ask again before the refresh (see "Rules").

### 3. Write the models

**Config**, at the top of each chosen model:

```sql
{{ config(
    materialized='incremental',
    incremental_strategy='merge',
    unique_key='order_id',
    on_schema_change='append_new_columns'
) }}
```

- `unique_key` is a list for a composite key: `unique_key=['order_id', 'line_no']`. A key column must not be null:
  `coalesce` it in the model, or build a single surrogate key.
- `on_schema_change='append_new_columns'`: new columns of the model are added, and the run does not fail. Old rows
  get NULL in them. A dropped or retyped column needs a full refresh: (`debug-dbt-run`), section 5.

**The strategy per adapter** (from dbt's strategy page):

| Adapter | `merge` or `delete+insert` | `append` | Microbatch needs |
|---|---|---|---|
| `dbt-duckdb` | `delete+insert` | `append` | nothing more |
| `dbt-postgres` | `delete+insert` | `append` | `unique_key` |
| `dbt-snowflake` | `merge` | `append` | nothing more |
| `dbt-bigquery` | `merge` | `merge` without `unique_key` (BigQuery has no `append`) | `partition_by` on the `event_time` column |
| `dbt-databricks` | `merge` | `append` | nothing more |

Another adapter: read dbt's strategy page.

Every filter must be valid SQL with and without `is_incremental()`: the first run builds the table from all rows.
Put the filter in the first CTE that reads the source, not after a join or an aggregation.

**Standard incremental, the dlt load (default).** Only completed loads count: rows of a failed load have a
`_dlt_load_id` but no `_dlt_loads` row with `status = 0`. The model reads the loads that are not yet in its own
table, so it needs no timestamps and no extra table of processed loads.

- Declare `_dlt_loads` as a table of the source in `_sources.yml`. (`create-dbt-models`) leaves `_dlt_*` tables
  out: this is the one exception.
- The staging model passes the source's load id on under another name, `_source_load_id`. Its own
  `_dlt_load_id` is the id of the dbt run (the `dlt_load_id()` macro), not the id of the load.
- The model keeps `_source_load_id`, so that `{{ this }}` knows which loads it processed.
- A nested table (`orders__items`) has no load id: join it to its parent row through `_dlt_parent_id` = `_dlt_id`
  and filter the parent.
- A load whose rows the model filters out never reaches `{{ this }}`, so later runs read it again and filter it out
  again: correct, only extra reads.
- A model that aggregates (one row per day from many loads) keeps no load id per source row: use the business column
  or microbatch for it.

```sql
with orders as (
    select *
    from {{ ref('stg_shop__orders') }}
    where _source_load_id in (
        select load_id from {{ source('shop', '_dlt_loads') }} where status = 0
    )
    {% if is_incremental() %}
      and _source_load_id not in (select processed._source_load_id from {{ this }} as processed)
    {% endif %}
)
```

Keep the alias `processed`: when the table has no `_source_load_id` yet, the run fails. Without the alias, the
database reads the column from the outer query, the filter selects no rows and the run still succeeds. When it
fails this way, do the full refresh (see "Rules").

dltHub's dbt generator (`dlthub dbt generate`) also processes the loads not yet processed, but keeps them in one
shared table of processed load ids. Do not copy that: a run that selects only some models does not record their
loads there.

**Standard incremental, a business column (alternative).** A lookback reads the last days again for rows that
arrive late, so the strategy must replace rows (`merge` or `delete+insert` with a `unique_key`):

```sql
with orders as (
    select * from {{ ref('stg_shop__orders') }}
    {% if is_incremental() %}
    where updated_at >= (select {{ dbt.dateadd('day', -3, 'max(updated_at)') }} from {{ this }})
    {% endif %}
)
```

- The model must select the filter column, so that `{{ this }}` has it.
- `append` without a key: `>` and no lookback; rows that arrive late with an older value are missed, say so.

**Microbatch.** No `is_incremental()` filter: dbt runs the model once per batch and filters its inputs itself.

```sql
{{ config(
    materialized='incremental',
    incremental_strategy='microbatch',
    event_time='created_at',
    batch_size='day',
    begin='2024-01-01',
    on_schema_change='append_new_columns'
) }}
```

- Set `event_time` on every input that dbt should filter per batch: on the source table in `_sources.yml`
  (`config: {event_time: created_at}`) and on the staging model (`{{ config(event_time='created_at') }}`, the
  column name after staging renamed it). An input without `event_time` is read whole for every batch.
- `begin` is the first day of the data: the first run and every full refresh start there. Take it from
  `min(<event_time>)`. A long history with `batch_size='day'` means many queries: offer `month` for the first build.
- `event_time`, `begin` and the batch bounds are in UTC.
- `lookback` (dbt's default is 1) has no effect when the job passes its interval: dbt processes exactly that window.
  When rows can arrive late, start the window of the job earlier (`run-transformations-in-jobs`, `dbt-jobs.md`,
  step 2).
- Never set `full_refresh=false` on the model: a refresh run of the job rebuilds it with `--full-refresh`
  (`run-transformations-in-jobs`, `dbt-jobs.md`, step 5).

**Keep `{{ dlt_load_id() }} as _dlt_load_id`** in every model. Rows that a run kept keep the id of the run that
wrote them; rows a run merged get its id.

### 4. Run twice locally

A model that was a `table` and is now incremental: the first run after the change rebuilds it, with
`run_params=["--full-refresh", "--select", "<model> <model>"]` passed to `dlthub.dbt.run` (a `table` loses nothing,
see "Rules"). Tell the user before.

1. **First run**: builds the full table. Report status and time per model from the trace, and the rows
   it wrote (query below).
2. **New source rows**: run the source pipeline again, so the second run has rows to process.
3. **Second run**: takes the incremental path. Report the same.

**Rows a run wrote.** Do not take them from the trace: depending on the adapter, its row count is empty or the size
of the whole table. Count the rows with the load id of the run, right after each run:

```sql
select count(*) from <model>
where _dlt_load_id = (select max(load_id) from _dlt_loads where status = 0)
```

Check with `dlt.dataset("<destination>", "<target_dataset>", schema="dbt_<project name>")`:
- no duplicates on the `unique_key`: `count(*)` equals `count(distinct <key>)`
- the count is plausible against the source: the distinct keys of the source rows for a model with one row per
  source row
- `_dlt_load_id`: rows that the second run did not touch keep the id of the first run; new, merged and lookback
  rows have the id of the second run (the newest `load_id` in `_dlt_loads` of the target dataset)
- the second run wrote only the new, changed and lookback rows: far fewer than the first run, unless most of the
  source changed
- the trace of the second run is faster than a full build

**Microbatch:** run two windows next to each other.
- In a job: `uv run dlthub local run <dbt job> --start 2026-11-01T00:00:00Z --end 2026-11-02T00:00:00Z`, then
  `--start 2026-11-02T00:00:00Z --end 2026-11-03T00:00:00Z`. The job passes `interval=dlt.current.interval()`.
- In a run script: pass the window as `run_params=["--event-time-start", "2026-11-01", "--event-time-end",
  "2026-11-02"]`. Both flags go together.
- Check: rows of both days, no row twice, no day missing.

The runner does not run `dbt retry`: a failed batch fails the run, and the next run processes the window again.
A failed run goes to (`debug-dbt-run`); come back here when it is fixed.

### 5. Next steps

Tell the user that the declared dbt tests did not run: the checks of step 4 are the only ones that ran.

```
Incremental models validated. What would you like to do next?
  1. Run the models as a job after the ingestion, with its interval and refresh → run-transformations-in-jobs
  2. Deploy the models → prepare-deployment
```

For a job, use (`run-transformations-in-jobs`): its `dbt-jobs.md` passes the interval to microbatch models and maps
a refresh to `--full-refresh`. Pass on the incremental models and their patterns. To deploy, use
`prepare-deployment`.

## Output

- the chosen models with their `config()` and filter; `event_time` on the sources and staging models of microbatch
  models; `_dlt_loads` in `_sources.yml` and `_source_load_id` in staging when a model filters on the load time
- the plan table of step 2 and the checks of step 4, reported to the user
