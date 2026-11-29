---
name: review-data-quality
argument-hint: "[pipeline-name] [check]"
description: "Use when a data quality check failed or the user asks for data quality results ('what failed', 'why does this check fail', 'which rows are bad', 'show me the data quality results'), for the metric behind a check, its failing rows, the load that brought them, and the history of checks and metric values. Not for defining checks (define-data-quality-checks)."
---

# Review data quality

Debug a failed check from the evidence: the report, the number behind the check, the rows, the load that brought
them, and the history. Name a cause only after the user has seen the rows.

**Reference**: [use the checks info](https://dlthub.com/docs/hub/data-quality.md#use-the-checks-info) |
[find the rows that failed](https://dlthub.com/docs/hub/data-quality.md#find-the-rows-that-failed) |
[read stored results](https://dlthub.com/docs/hub/data-quality.md#read-stored-results)

The queries of this skill are in [reading-results.md](reading-results.md).

Parse `$ARGUMENTS`:
- `pipeline-name` (optional): the dlt pipeline.
- `check` (optional): the name of one check as the report prints it, for example `orders.payment_method__is_in`.

**Handed over from another skill?** The checks info of the failing run is in the session: start at step 2.

Work on **one table and one check at a time**.

## 1. Get the report of the run

- The run is at hand: the checks info that `dq.run` returned, or `ex.info` when the script raised
  `DataQualityChecksFailed`.
- Otherwise read the last run from storage: "The last run" in [reading-results.md](reading-results.md).

Paste the failed checks. When all checks passed and the user only wants the results, show the report, offer the
history (step 4) and stop.

## 2. Find the number behind the check

Print the report with `info.asstr(verbosity=1)`, or read it from storage with "The metric behind a check". Say which
metric broke the check and its value, for example: `payment_method__is_in` fails on an `invalid_count` of 1.
[Metrics behind the built-in checks](https://dlthub.com/docs/hub/data-quality.md#metrics-behind-the-built-in-checks)
lists them.

## 3. Show the rows and the load that brought them

Select the failing rows with the same check object that the pipeline code or the `dq.run` call uses. For a check
derived from a schema hint, write the check it stands for, for example `is_primary_key("id")` or `references()`:

```python
suite = dq.CheckSuite(
    dataset, checks={"orders": [dq.checks.is_in("payment_method", ["card", "cash", "voucher"])]}
)
rows = suite.get_failures("orders", "payment_method__is_in").df()
print(rows.head(20))
print(rows.groupby("_dlt_load_id").size())
```

The `_dlt_load_id` of a row is the load that wrote it. Look it up in `_dlt_loads` for its time ("Failing rows per
load" in [reading-results.md](reading-results.md)).

- All failing rows come from one load: that pipeline run brought them.
- They are spread over many loads: the problem was always there.
- A value check, such as `freshness`, has no rows and `get_failures` raises for it: show its value and threshold, the
  newest value of the column, and the time of the latest load.

Use `execute_sql_query` only for what goes beyond this, one table and one question at a time.

## 4. Find since when

Read the history of the check and of its metric from storage ("The history of a check", "The history of a metric").
Show the run where the current failure started, and its `checked_load_id`: the data load that this run saw.

## 5. Name the cause

State the cause with the rows and numbers that support it, then ask the user before you act:

| Evidence | Likely cause | Fix |
|---|---|---|
| The failing rows are all in one recent load | The source sent bad records in that run, or the pipeline changed | Fix it in the toolkit that built the pipeline |
| `is_unique` or `is_primary_key` fails, the copies are in different loads | Rows are appended on every run | A merge write disposition with the key, in the pipeline |
| `is_in` fails on a value that appears from one load on | The source added a value | Confirm it is valid, then extend the list |
| `references` fails | The other table loads later, is filtered, or covers another time range | Load order and filters of both resources |
| `freshness` fails and `checked_load_id` is old | The pipeline did not run, or its load failed | The run history of the pipeline |
| `freshness` fails and the loads are recent | The source has no new data, or the column is not the one the user means | Ask the user |
| The check fails since its first run | The check never matched the data | Adjust the check |
| A metric jumps: `row_count` drops, `null_rate` rises | A truncated load, a changed filter, a changed source | Compare the rows of the two loads |

## 6. Fix and prove it

- **The check is wrong**: back to (`define-data-quality-checks`) with the check and its rows.
- **The data is wrong at the source**: hand over to the toolkit that built the pipeline, for example
  **rest-api-pipeline** (`adjust-endpoint`) or **sql-database-pipeline** (`adjust-table`), with the table, the failing
  rows and the load.
- **The data needs a closer look**: hand over to **data-exploration** (`explore-data`) with the table and the column.
- **Bad records must never reach the destination**: a check cannot do that. Propose a schema contract, see
  [data quality lifecycle](https://dlthub.com/docs/hub/data-quality/lifecycle.md).

After a fix, run again with step 3 of (`run-data-quality`) and show the new report next to the old one.
