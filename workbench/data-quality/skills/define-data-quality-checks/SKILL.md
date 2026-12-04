---
name: define-data-quality-checks
argument-hint: "[pipeline-name] [table]"
description: "Use when the user wants to define, try or change data quality checks and metrics on a table or column, for unique, not null, allowed values, freshness and references checks, a business rule as a check, trial runs on the loaded data and the rows that fail a check. Not for writing agreed checks into the pipeline (run-data-quality)."
---

# Define data quality checks

Develop checks the way you develop code: against the real data, in a loop. Look at a table, try a check, read the
report, look at the rows that fail, adjust. Nothing is written into the pipeline until the user agrees.

**Reference**: [available checks](https://dlthub.com/docs/hub/data-quality.md#available-checks) |
[add checks at run time](https://dlthub.com/docs/hub/data-quality.md#add-checks-at-run-time) |
[find the rows that failed](https://dlthub.com/docs/hub/data-quality.md#find-the-rows-that-failed) |
[built-in metrics](https://dlthub.com/docs/hub/data-quality/advanced.md#built-in-metrics)

Parse `$ARGUMENTS`:
- `pipeline-name` (optional): the dlt pipeline.
- `table` (optional): work on this table only.

Opened without (`setup-data-quality`)? Do its steps 1 and 2 first: the pipeline, the tables and their hints.

Work on **one table at a time**. All code in this skill is throwaway: scripts in the system temp dir, on the active
profile.

## 1. Profile the table

Before you propose a check, get the numbers it would be built on. Use `execute_sql_query`, one question at a time:

| The user says | Look at |
|---|---|
| "X is one of ..." | the distinct values of X and how many rows each has |
| "X is always set" | the number of nulls in X |
| "X identifies a record" | the number of rows against the number of distinct X |
| "X is in a range", "a rule holds" | minimum and maximum, and the rows that break the rule |
| "the table is fresh" | the newest value of the timestamp, and how old it is now |
| "X exists in another table" | the values of X without a match in the other table |

Show the result. When the data disagrees with what the user said, for example four statuses where they named two,
show it and ask before you go on.

## 2. Pick the checks

Propose each check from the numbers of step 1, in the user's words first and as a check second. A check derived from
a schema hint comes first, then a built-in check. A custom check is the last resort.

Take each check from [available checks](https://dlthub.com/docs/hub/data-quality.md#available-checks). The choices
that table does not make for you:

- **A schema hint already states the rule** (`primary_key`, `unique`, `nullable: false`, `references`): write no
  check. dlt derives it from the hint, see
  [derive checks from schema hints](https://dlthub.com/docs/hub/data-quality.md#derive-checks-from-schema-hints).
- **A key without a hint**: `is_primary_key` when the column identifies a record, `is_unique` when nulls are allowed.
- **A key that must exist in another table**: this needs the `references` hint on the resource, then `references()`
  checks it. See [references](https://dlthub.com/docs/hub/data-quality.md#reference-check). Until the hint is loaded, the
  query of step 1 is the trial.
- **A rule on rows**: `case("<SQL condition>", name="<readable_name>")`. A row fails when the condition is null, so
  write `col IS NULL OR col >= 0` when nulls are fine.
- **Freshness**: take `max_age` from the lag you measured in step 1, with a margin. See
  [freshness](https://dlthub.com/docs/hub/data-quality.md#freshness-check).
- **A rule on a rate** ("at most 1% nulls"): built-in row checks pass only with 0 failing rows. This is a
  [custom check](https://dlthub.com/docs/hub/data-quality/advanced.md#custom-checks-and-metrics).

## 3. Try them at run time

Run the candidates alone. The pipeline code is not touched:

```python
trial = {
    "orders": [
        dq.checks.is_in("payment_method", ["card", "cash", "voucher"]),
        dq.checks.case("amount > 0", name="amount_positive"),
    ]
}
info = dq.run(pipeline, checks=trial, include_registered=False)
print(info.asstr(verbosity=1))
```

`pipeline` is the object from step 3 of (`setup-data-quality`). Paste the report as it is, not a summary of it.

Each trial stores its results in the dataset. To keep trials out of a dataset, for example on production data, add
`results_pipeline=dlt.pipeline("dq_trial", destination="duckdb")`: the report lists the same checks, and the results
go to the dataset of that scratch pipeline.

## 4. Look at the rows that fail

For each failed check, show the rows before any decision:

```python
suite = dq.CheckSuite(pipeline.dataset(), checks=trial)
for failed in info.failed_checks:
    if failed["success_count"] is None:
        continue  # a value check has no rows
    rows = suite.get_failures(failed["table_name"], failed["check_qualified_name"])
    print(failed["check_qualified_name"])
    print(rows.df().head(10))
```

A value check, such as `freshness`, has no rows and `get_failures` raises for it. The report shows its value and its
threshold.

Then ask for each check: **is the data wrong, or the check?**

- The data is wrong: the check does its job. Keep it.
- The check is wrong (a valid value is missing from the list, nulls are fine): adjust it and go back to step 3.

Never loosen a check without showing the rows that it then lets through.

## 5. Repeat until the report says what the user expects

After each change, run again and show the new report next to the previous one. Name the checks whose value changed.

## 6. Add metrics on top of the checks

The checks store metrics on every run already: `row_count` of each table with a row check, and the metrics that the
checks are evaluated on, see
[metrics behind the built-in checks](https://dlthub.com/docs/hub/data-quality.md#metrics-behind-the-built-in-checks).
Show what the agreed checks give, from the last trial:

```python
print(info.metrics_report())
```

Add a metric only for a value the user wants to follow over time and that is not in this list:

- `row_count` for a table without a row check.
- What the user asked to track, for example the rate of nulls in an optional column, or mean, minimum and maximum of
  an amount. The full list is in
  [built-in metrics](https://dlthub.com/docs/hub/data-quality/advanced.md#built-in-metrics).
- A value of the whole dataset, such as `total_row_count`: it goes into `dataset_metrics=` and is declared on the
  source, not on a table.

Run the additions together with the checks and paste the values. See
[add metrics at run time](https://dlthub.com/docs/hub/data-quality.md#add-metrics-at-run-time):

```python
more = {
    "orders": [dq.metrics.column.mean("amount"), dq.metrics.column.null_rate("customer_id")],
    "customers": [dq.metrics.table.row_count()],
}
info = dq.run(pipeline, checks=trial, metrics=more, include_registered=False)
print(info.metrics_report())
```

## 7. Agree on the set

Show the final list for each table: the checks by the names the report prints, the added metrics, and the last
report.

**STOP**: get a yes before anything is written into the pipeline.

## Next

Continue with (`run-data-quality`). It gets the pipeline, the agreed checks and added metrics for each table, and the
last report.
