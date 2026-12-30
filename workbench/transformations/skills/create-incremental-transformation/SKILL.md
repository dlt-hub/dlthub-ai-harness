---
name: create-incremental-transformation
description: "Use when a transformation should process only new or changed rows: runs take too long, it runs as a job with an interval, or the user asks about a cursor, dlt.sources.incremental, with_cursor, load ids or incremental_mode in a @dlt.hub.transformation, for a range from the scheduler interval or from the last run. Not for freshness and refresh between jobs (run-transformations-in-jobs) or incremental dbt models (create-incremental-dbt-models)."
argument-hint: "[transformation]"
---

# Create an incremental transformation

**Read first**
- Incremental transformations: https://dlthub.com/docs/hub/transformations.md#incremental-transformations
- Scheduler intervals of jobs: https://dlthub.com/docs/hub/pipeline-operations/triggers.md#scheduler-driven-intervals
- Ranges, boundary rows and `lag`: https://dlthub.com/docs/general-usage/incremental/cursor.md

An incremental transformation processes one slice of its source tables on each run. Its incremental is the same
`dlt.sources.incremental` as on a resource: a function argument, or `incremental=` on the decorator. You decide two
things: where the range of a run comes from (step 1), and where dlt applies the filter (step 2).

**Requires:** a transformation from (`create-transformation`) that runs.

## Blockers

- **A table that has data changes its meaning.** A switch from `replace` to `append` or `merge`, or another
  cursor, needs a yes, and usually one refresh run.
- **A refresh run drops or truncates data.** Get a yes first.

## 1. Pick where the range comes from

| Range | Use when |
|---|---|
| **The scheduler interval** (recommended) | the transformation runs as a job on a schedule |
| **Continue from the last run** | nothing schedules it, or the cursor is the load time (step 4) |

**What a scheduler interval is.** A job that declares `interval={"start": ...}` and a schedule gets a window for
each job run: the time between the last two ticks. A daily job that starts on November 3 at 00:00 gets November 2
00:00 to November 3 00:00. The window, not the last run, decides which rows the run processes:

```toml
# .dlt/config.toml: every incremental in every job takes the window of its job run
[jobs]
incremental_mode = "interval"
```

- **Declare the cursor with a type and a half-open range**:
  `dlt.sources.incremental[datetime]("created_at", range_start="closed", range_end="open")`. Windows next to each
  other then never overlap.
- **No cursor state is kept.** The same window gives the same input, so a retry and a backfill are safe to plan.
  The output is another matter: an `append` transformation appends the same rows again when one window runs
  twice. Rerun a window with `merge` and a primary key, or with a refresh run.
- **The first job run and a refresh run** get one window from `interval.start` to the last tick. **Missed ticks**
  give one window that covers them all.
- **A rollup needs whole buckets.** Widen the window in the job, before the transformation runs:
  `dlt.current.interval.apply_full_days()`. Add `.apply_lag("0 0 * * *", count=3)` to aggregate the last three days
  again, for rows that arrive late.
- For one cursor only, set `allow_external_schedulers=True` on it. For a job that must keep its own cursor state
  in such a workspace, set `incremental_mode="pipeline"` on its job decorator.

**Continue from the last run.** Without an interval, dlt stores the last cursor value in the state of the pipeline
that runs the transformation, and the next run starts there. Set `initial_value`, and `range_start="open"` with
`append`: the docs page has the boundary rules.

## 2. Pick where dlt applies the filter

**On the result (automatic).** Yield a relation, a SQL string or an ibis expression, and dlt filters the result
on the cursor column. The column must be in the result:

```python
@dlt.hub.transformation(
    write_disposition="append",
    primary_key="id",
    incremental=dlt.sources.incremental[datetime]("created_at", range_start="closed", range_end="open"),
)
def paid_orders(dataset: dlt.Dataset) -> Any:
    yield dataset("SELECT id, created_at, amount, amount * 100 AS amount_cents FROM orders")
```

**On the source table.** Call `.incremental(cursor)` on the table that you read. The call filters that table and
moves the cursor, and dlt leaves the result alone. Use it when the result has no cursor column:

```python
@dlt.hub.transformation(write_disposition="append")
def order_amounts(
    dataset: dlt.Dataset,
    created_at: dlt.sources.incremental[datetime] = dlt.sources.incremental(
        "created_at", range_start="closed", range_end="open"
    ),
) -> Any:
    yield dataset.table("orders").incremental(created_at).select("id", "amount")
```

dlt then warns that `created_at` received no data. That is expected.

**On both.** A rollup filters its input on one column and its result on another. `with_cursor()` gives a copy of
the cursor for the input, and dlt still filters the result on the declared cursor. With `merge`, a bucket that
gets late rows is replaced:

```python
@dlt.hub.transformation(write_disposition="merge", primary_key="day")
def daily_orders(
    dataset: dlt.Dataset,
    day: dlt.sources.incremental[datetime] = dlt.sources.incremental(
        "day", on_cursor_value_missing="exclude"
    ),
) -> Any:
    orders = dataset.table("paid_orders", incremental=day.with_cursor("created_at")).to_ibis()
    yield orders.group_by(day=orders.created_at.date()).aggregate(
        orders=orders.count(), amount=orders.amount.sum()
    )
```

In SQL text, embed the filtered table as a subquery: `dataset.table(...).to_sql(_raw_query=True)` gives its SQL.
Without the copy, dlt filters only the result, after the aggregation of the whole input.

When the destination has a destination toolkit with tables that the destination refreshes on its own, offer them
next to these patterns: the destination then processes the changed rows, without a cursor or a job.

## 3. Set the cursor, the write disposition and the primary key

| The transformation | Cursor | `write_disposition` | `primary_key` |
|---|---|---|---|
| copies or enriches rows | a column of the source rows (`created_at`, `updated_at`, an increasing `id`) | `append`, or `merge` when rows change | the row key |
| aggregates into buckets | the bucket column of the result (`day`), with `with_cursor()` on the input | `merge` | the grain of a bucket |
| follows the loads of the source pipeline | `_dlt_loads.inserted_at` (step 4) | `append` | only with `merge` |

The type of the cursor (`dlt.sources.incremental[datetime]`) matches the column type at the destination. Use
timezone-aware values: `datetime(2020, 1, 1, tzinfo=timezone.utc)`.

## 4. Follow the loads of the source pipeline

When the source table has no usable time column, process it load by load. The cursor is `_dlt_loads.inserted_at`:
the time when a load was created. Do not compare `_dlt_load_id` values yourself.

```python
@dlt.hub.transformation(write_disposition="append")
def orders_by_load(
    dataset: dlt.Dataset,
    loaded_at: dlt.sources.incremental[datetime] = dlt.sources.incremental(
        "_dlt_loads.inserted_at", range_start="open"
    ),
) -> Any:
    yield dataset.table("orders").incremental(loaded_at)
```

- dlt joins `_dlt_loads` only to filter: the result gets no column of it. Do not write the join yourself.
- It works on `dataset.table(...)`, not on a SQL string.
- **It continues from the last run.** A load arrives after the window that it covers, so a scheduler interval
  does not fit this cursor. In a workspace with `incremental_mode = "interval"`, give the job
  `incremental_mode="pipeline"`.

## 5. Rules and gotchas

- **`merge` requires `primary_key`**: without it the rows are not deduplicated.
- **A primary key on an `append` transformation** is also the deduplication key of the cursor. With `merge` and
  `replace` it is not: the boundary bucket is read again and merged.
- **`LIMIT` is refused** on a relation whose cursor keeps state: a limited result would skip rows.
- **`Can't raise on NULL cursor values`**: SQL cannot raise on a row, so dlt leaves rows with a NULL cursor out
  and warns. Set `on_cursor_value_missing="exclude"`, or `"include"` to keep them.
- **Several yields share one cursor.** It moves to the highest value of all of them, so a source table that lags
  behind loses rows. Give each source table its own transformation.
- **`lag`** reads a trailing range again for late rows. Its unit follows the cursor: days for a date, seconds for
  a datetime. https://dlthub.com/docs/general-usage/incremental/lag
- **`columns=` hints still apply**: a column that may be NULL on the first run needs one, as in
  (`create-transformation`).
- **One destination or two**: on the same data location dlt runs the SQL in the destination. Across data
  locations it moves Arrow batches, and filters them after the read unless you call `.incremental()` yourself.

## 6. Test on this machine

Load the source first, then run the transformation for the same window. With a job (`dlthub local run` gives the
window that a scheduler would give):

```sh
uv run dlthub local run <ingestion job> --start 2026-11-01T00:00:00Z --end 2026-11-03T00:00:00Z
uv run dlthub local run <transformation job> --start 2026-11-01T00:00:00Z --end 2026-11-03T00:00:00Z
uv run dlthub local run <transformation job> --start 2026-11-03T00:00:00Z --end 2026-11-04T00:00:00Z
uv run dlthub local run <transformation job> --refresh     # after a yes: from interval.start to the last tick
```

- The job prints its window with `print(dlt.current.interval())`. Without `--start` a local run gets the last
  window that closed.
- Check the row counts after each run with `get_row_counts`: the first window, then only the rows of the next
  one. Do not run one window twice with `append`.
- A refresh run reloads only when the job sets `auto_refresh_pipeline_mode`:
  (`run-transformations-in-jobs`), step 5.

A transformation that is not a job runs as a script, and continues from its last run:

```sh
uv run python transformations/<cdm-name>_to_cdm.py     # twice: the second run loads no rows
uv run dlthub local pipeline info <cdm-name>           # the stored cursor
```

Done when two windows next to each other give no duplicate and no missing row.

## Handovers

- The transformation as a job with a schedule and an interval → (`define-and-debug-jobs-locally`).
- A chain of jobs that waits for fresh data, a refresh or a backfill → (`run-transformations-in-jobs`).
- A SQL or dialect error → (`debug-transformation`).
- A dbt model that should process only new rows → (`create-incremental-dbt-models`).
