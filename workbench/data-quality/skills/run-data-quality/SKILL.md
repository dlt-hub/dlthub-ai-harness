---
name: run-data-quality
argument-hint: "[pipeline-name]"
description: "Use when the user wants to run data quality checks on a loaded pipeline or after every load ('run my checks', 'check the data now', 'fail the pipeline when a check fails'), for checks declared in the pipeline code, raising or alerting on failed checks, and values compared with earlier loads. Not for developing checks (define-data-quality-checks) or a check that failed (review-data-quality)."
---

# Run data quality

Make the agreed checks permanent, run them after each load, and use what a run gives the script: the checks info of
the run and the results stored in the dataset.

**Reference**: [run checks on your data](https://dlthub.com/docs/hub/data-quality.md#run-checks-on-your-data) |
[use the checks info](https://dlthub.com/docs/hub/data-quality.md#use-the-checks-info) |
[read stored results](https://dlthub.com/docs/hub/data-quality.md#read-stored-results)

Expected in the session: the pipeline, and the checks and added metrics that the user agreed to in
(`define-data-quality-checks`). To run what the pipeline declares already ("run my checks"), start at step 3.

## 1. Decide when the checks run

**Recommend: right after `pipeline.run`, in the pipeline script.** Every load gets a result, the result describes the
data that the load just wrote, and the script can stop on a failed check before the steps that come after it, such
as transformations.

```python
pipeline.run(source)
info = dq.run(pipeline)
```

Propose a script of its own only in these cases:

- The pipeline code must not change.
- The checks need another schedule than the load. A `freshness` check that runs only after a load cannot report a
  pipeline that stopped running.

That script loads nothing. It takes the dataset from the pipeline that loads it:

- Import the pipeline when a module creates it at the module level.
- Otherwise create the same pipeline: the same name, destination and dataset name
  (`uv run dlthub local pipeline info <name>` shows them). No local state is needed, so the script also runs as a job
  and on another machine:

  ```python
  pipeline = dlt.pipeline("<name>", destination="<destination>", dataset_name="<dataset_name>")
  info = dq.run(pipeline)
  ```

- `dlt.attach()` comes last: it needs the local state of the pipeline. Use it only for a pipeline that ran earlier in
  the same job run.

Ask the user where the script goes, for example `dq_run.py` next to the pipeline. Never run the user's pipeline script
only to check data that is loaded already: it loads the source again.

## 2. Write the checks

Read the pipeline file and decide where each check lives. Do not leave it as an open question:

| Situation | Where it goes |
|---|---|
| The user owns the resource code | `@dq.with_checks` and `@dq.with_metrics` above `@dlt.resource`: [declare checks](https://dlthub.com/docs/hub/data-quality.md#1-declare-checks-on-your-resources), [declare metrics](https://dlthub.com/docs/hub/data-quality.md#declare-metrics-on-your-resources) |
| The resource comes from a built-in source (`sql_database`, `rest_api`, `filesystem`) | `dq.with_checks(resource, ...)` after the source is created: [existing resource](https://dlthub.com/docs/hub/data-quality.md#add-checks-to-an-existing-resource) |
| The pipeline code must not change | `checks=` and `metrics=` in the `dq.run` call, see step 4 |
| A schema hint states the rule | No check. Pass `include_schema_derived_hints=True` to `dq.run` |

Declared checks and metrics go into the existing pipeline file, next to the resource they describe. Dataset metrics
go on the source.

**STOP**: show the diff and get a yes before any file changes.

## 3. Run and read the report

Run the script with `uv run python <script>`. The first run on a dataset creates the results tables `_dlt_checks` and
`_dlt_dq_metrics`: when the baseline of (`setup-data-quality`) did not run, say so and get a yes first.

`dq.run` stores the results and returns the checks info. It does not raise when a check fails:

```python
info = dq.run(pipeline)
print(info.asstr(verbosity=1))
```

Paste the report as it is, not a summary of it. With a failed check, continue in (`review-data-quality`): the checks
info is in the session.

| What happens | Cause | Do |
|---|---|---|
| `DataQualityChecksFailed` | A check failed in a run with `raise_on_failed_checks=True`. The results are stored | The checks info is `ex.info`: read the report, then (`review-data-quality`) |
| A warning that there is nothing to compute | The schema has no checks or metrics yet: declared ones reach the schema when the pipeline runs | Run the pipeline once, or pass the checks to `dq.run` |
| The same warning, and the pipeline declares checks | The dataset comes from `dlt.dataset()` without `schema=`: it opens the newest schema, `_dlt_data_quality` after the first run | Take the dataset from the pipeline, see step 1 |
| `DestinationConnectionError` with "Could not set lock on file" (DuckDB) | Another process holds the file: the dashboard, another run | Close it and run again |
| Another `DestinationConnectionError` | Destination settings or credentials | Check the secrets. A destination with a destination toolkit: the known failures of its connection skill |
| `UnsupportedMeasureException`: a metric "can't be computed" on the destination | For example `median` or `quantile` | Replace the metric: [what differs between destinations](https://dlthub.com/docs/hub/data-quality/advanced.md#what-differs-between-destinations) |
| A table or column is not found | The name, destination or dataset differs from the pipeline that loaded the data, or the profile does | Compare with `uv run dlthub local pipeline info <name>` and `uv run dlthub profile info` |

## 4. Use the checks info in the script

`dq.run` returns the checks info of this run. Ask the user what the script does with it, then write only that. Never
leave it unused: a script that ignores the checks info hides every failed check.

**Print the report.** `print(info)` gives one line for each check, failed checks first. `info.asstr(verbosity=1)` adds
the description of each check and the metric values. `info.checks_report()` and `info.metrics_report()` give one part.

**Raise, or carry on.** A failed check does not stop the script. Ask the user what it does in production:

- Stop the script, so that the steps after `dq.run` do not run on bad data: pass `raise_on_failed_checks=True`.
  `dq.run` then raises `DataQualityChecksFailed` after the results are stored, with the checks info in `ex.info`.
- Act in code first:

```python
info = dq.run(pipeline)
if info.has_failed_checks:
    names = [f'{check["table_name"]}.{check["check_qualified_name"]}' for check in info.failed_checks]
    send_alert(names)  # the user's own function
    info.raise_on_failed_checks()  # leave out to carry on
```

Details: [decide what a failed check does](https://dlthub.com/docs/hub/data-quality.md#decide-what-a-failed-check-does).

**Choose what a run includes.**

| Pass to `dq.run` | The run |
|---|---|
| `include_schema_derived_hints=True` | adds the checks derived from schema hints |
| `include_metrics=False` | computes the checks and only the metrics they are evaluated on |
| `include_checks=False` | computes the declared metrics only |
| `include_registered=False` | computes only what the call passes |

**Add checks and metrics for one run.** They run together with the declared ones, and one with the same name
replaces the declared one. See
[add checks at run time](https://dlthub.com/docs/hub/data-quality.md#add-checks-at-run-time) and
[add metrics at run time](https://dlthub.com/docs/hub/data-quality.md#add-metrics-at-run-time):

```python
info = dq.run(
    pipeline,
    checks={"customers": [dq.checks.is_not_null("email")]},
    metrics={"orders": [dq.metrics.column.null_rate("customer_id")]},
    dataset_metrics=[dq.metrics.dataset.total_row_count()],
)
```

**Get the results as data.** `info.checks` and `info.metrics` are `dlt.Relation` objects over the rows that this run
wrote to the results tables:

```python
failed = info.checks.df().query("outcome == 'fail'")
print(failed[["table_name", "check_qualified_name", "check_value", "threshold"]])
```

In `info.metrics`, integers are in `metric_value` and other types in `metric_value__v_<type>`. For the values, use
`info.metrics_report()` or `dq.read_metric`.

**Get the rows that failed.** `CheckSuite` needs the check objects, so keep them in a variable that `with_checks`
also takes:

```python
orders_checks = [dq.checks.is_in("payment_method", ["card", "cash", "voucher"])]
suite = dq.CheckSuite(pipeline.dataset(), checks={"orders": orders_checks})
rows = suite.get_failures("orders", "payment_method__is_in").df()
```

The loop over all failed checks is in step 4 of (`define-data-quality-checks`). See
[find the rows that failed](https://dlthub.com/docs/hub/data-quality.md#find-the-rows-that-failed).

## 5. Use the stored results

Every run appends its results to `_dlt_checks` and `_dlt_dq_metrics` in the dataset. Nothing is overwritten, so the
dataset holds the history of every check and metric.

- Read it with `dq.read_check`, `dq.read_metric` and `dq.read_metrics`. They return a `dlt.Relation` with the newest
  results first: use `.df()`, `.arrow()` or `.fetchall()`.
- Each row has two load ids: `_dlt_load_id` is the data quality run, `checked_load_id` is the load of the data that
  the run saw.
- The queries, one for each question, are in `reading-results.md` of (`review-data-quality`).

A value that depends on earlier loads is computed in the script from this history and is not stored. For example the
z-score of the rows that the last load added, see
[stateful metrics](https://dlthub.com/docs/hub/data-quality/advanced.md#derive-stateful-metrics-from-the-history):

```python
history = dq.read_metric(pipeline.dataset(), table="orders", metric="row_count").df()
per_load = history.drop_duplicates("checked_load_id").iloc[::-1]  # one value for each load, oldest first
added = per_load["metric_value"].diff().dropna()
z_score = (added.iloc[-1] - added.iloc[:-1].mean()) / added.iloc[:-1].std()
```

Above 3 or below -3, send an alert or raise as for a failed check.

## Next

- A check failed: (`review-data-quality`).
- To run on a schedule, the script is a job: start with `prepare-deployment`. Pass the script path and the pipeline
  name.
