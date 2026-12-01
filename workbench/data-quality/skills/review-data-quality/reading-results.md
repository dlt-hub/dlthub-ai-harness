# Reading data quality results

Every `dq.run` appends its results to two tables of the dataset: `_dlt_checks` has one row for each check in each
run, `_dlt_dq_metrics` one row for each metric value in each run. Nothing is overwritten. Their columns are in
[results tables](https://dlthub.com/docs/hub/data-quality.md#results-tables).

Each row has two load ids:

- `_dlt_load_id`: the data quality run that wrote the row. All rows of one run share it.
- `checked_load_id`: the latest load of the data when that run started. It tells which version of the data the result
  describes.

All queries start from the dataset of the pipeline that loaded the data (`uv run dlthub local pipeline info <name>`
shows its settings). The readers return a `dlt.Relation` with the newest results first:

```python
import dlt
from dlt.hub import data_quality as dq

pipeline = dlt.pipeline("<name>", destination="<destination>", dataset_name="<dataset_name>")
dataset = pipeline.dataset()
```

Run them as throwaway scripts in the system temp dir. Docs:
[read stored results](https://dlthub.com/docs/hub/data-quality.md#read-stored-results).

## The last run

```python
last_load_id = dataset.latest_load_id(schema_name="_dlt_data_quality")
checks = dq.read_check(dataset, load_ids=[last_load_id]).df()
print(checks[["table_name", "check_qualified_name", "outcome", "check_value", "threshold"]])
```

`outcome` is `pass` or `fail`. For a check on rows, `check_value` is the number of rows that failed.

## The history of a check

```python
history = dq.read_check(dataset, table="orders").df()
history = history[history["check_qualified_name"] == "payment_method__is_in"]
print(history[["_dlt_load_id", "loaded_at", "outcome", "check_value", "checked_load_id"]])
```

The first row is the most recent run. Go down while the outcome is `fail`: the last of these rows is the run where
the check started to fail.

## The history of a metric

`read_metric` reads one metric: declared, used by a check, or passed to `dq.run`. Leave out `column` for a table
metric, and `table` too for a dataset metric:

```python
trend = dq.read_metric(dataset, table="orders", column="payment_method", metric="invalid_count").df()
print(trend[["_dlt_load_id", "metric_name", "metric_value", "checked_load_id"]])
```

`read_metrics(dataset, load_ids=[last_load_id])` returns all metric values of a run.

## The metric behind a check

A check result points to its metric value with `metric_id`, in the same run:

```python
metrics = dq.read_metrics(dataset, load_ids=[last_load_id]).df()
joined = checks.merge(metrics, on=["_dlt_load_id", "metric_id"], suffixes=("", "_metric"))
print(joined[["check_qualified_name", "outcome", "metric_name", "metric_value"]])
```

`read_metrics` has integers in `metric_value` and other types in `metric_value__v_<type>`, for example the `maximum`
behind a `freshness` check in `metric_value__v_timestamp`. `read_metric` returns one `metric_value` column.

## Failing rows per load

`rows` are the failing rows of a check, from `dq.CheckSuite(...).get_failures(...).df()`:

```python
print(rows.groupby("_dlt_load_id").size())
loads = dataset.table("_dlt_loads").df()
print(loads[["load_id", "schema_name", "inserted_at"]])
```

`_dlt_loads` lists the loads of the data and, under the schema `_dlt_data_quality`, the data quality runs.

## Several sources in one dataset

The readers return the results of the schemas of the dataset you pass. Pass `all_schemas=True` for the results of
all schemas that are stored in the dataset. See
[several sources in one dataset](https://dlthub.com/docs/hub/data-quality.md#several-sources-in-one-dataset).

Results that a `results_pipeline` wrote are in the dataset of that pipeline: read them from its `dataset()` with
`all_schemas=True`.

## Results written by an older dlthub

If the readers raise `DataQualityResultsOutdated`, the results tables come from an older version. One `dq.run`
upgrades them.
