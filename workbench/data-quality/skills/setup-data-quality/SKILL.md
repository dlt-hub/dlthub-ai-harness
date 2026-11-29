---
name: setup-data-quality
argument-hint: "[pipeline-name]"
description: "Use when the user wants to set up, enable or add data quality to a dlt pipeline, or to monitor its tables on every load ('add data quality to my pipeline', 'I want to check data quality'), for a first look at the loaded tables and a baseline report of the checks that its schema hints imply. Not for a check that failed or for stored results (review-data-quality)."
---

# Setup data quality

Get close to the data before any check is written: what was loaded, what its schema already promises, and whether the
data keeps those promises.

Data quality here is continuous: checks and metrics run after every load and build a history in the dataset. Do not
answer the request with a one-off notebook or query.

**Reference**: [how checks and metrics work](https://dlthub.com/docs/hub/data-quality.md#how-it-works) |
[derive checks from schema hints](https://dlthub.com/docs/hub/data-quality.md#derive-checks-from-schema-hints)

Parse `$ARGUMENTS`:
- `pipeline-name` (optional): the dlt pipeline. If omitted, list the pipelines and ask.

**Handed over from another toolkit or skill?** The pipeline, its dataset and tables are in the session already: skip
step 1 and do not ask for them again.

## 1. Confirm the pipeline

- List the pipelines with the `list_pipelines` MCP tool. If it returns nothing, run `uv run dlthub local pipeline list`.
- No pipeline at all: the pipeline must run once in this workspace before its data can be checked. Say so, ask for
  the name, and wait.
- Confirm the exact name before any other call. A wrong name makes every later lookup come back empty.
- `dq.run` needs `dlthub` 0.33 or later:

  ```
  uv run python -c "import dlthub; print(dlthub.__version__)"
  ```

  On an older version, propose `uv add "dlthub>=0.33"` and wait for a yes.

## 2. Look at the data

Build one overview from the MCP tools. Leave out the `_dlt_*` tables.

- `list_tables` and `get_row_counts`: the tables and how many rows each has. A table with 0 rows is a finding.
- `get_table_schema` for each table: the hints that dlt derives checks from (`primary_key`, `unique`,
  `nullable: false`, `references`), and the checks and metrics that are already declared (`x-dq-checks`,
  `x-dq-metrics`).
- `preview_table` for the tables the user cares about: a few real rows.

Show it to the user, for example:

```
Pipeline "shop", dataset "shop_dataset"
  customers   1,204 rows   primary_key: id
  orders     18,377 rows   primary_key: id, references customers(id) on customer_id
  payments    9,150 rows   no hints
```

## 3. Run the baseline

The baseline runs the checks that the schema hints imply, with nothing declared yet. It tells the user in one report
whether the data keeps the promises of its own schema.

**STOP**: this is the first data quality run on the dataset. It creates the results tables `_dlt_checks` and
`_dlt_dq_metrics` there. Say so and get a yes.

Run it as a throwaway script in the system temp dir:

```python
import dlt
from dlt.hub import data_quality as dq

# the pipeline that loaded the data: `uv run dlthub local pipeline info <name>` shows these settings
pipeline = dlt.pipeline("<name>", destination="<destination>", dataset_name="<dataset_name>")
info = dq.run(pipeline, include_schema_derived_hints=True)
print(info.asstr(verbosity=1))
```

Paste the report as it is, not a summary of it. Each line is one check with the number of rows that failed, and
`verbosity=1` adds the metric values behind the checks. See
[use the checks info](https://dlthub.com/docs/hub/data-quality.md#use-the-checks-info).

- A check fails: the data breaks a promise of its own schema. Offer (`review-data-quality`) to see the rows behind
  it, now or after the checks are defined.
- `dq.run` warns that there is nothing to compute: the schema has no hints. Nothing was stored. Continue.

## 4. Ask what the schema does not say

Hints cover keys, nulls and references. Ask for the rest in plain language, for the tables that matter to the user:

- which columns identify a record, when no key is declared
- which columns must always have a value
- which values or ranges are allowed ("status is one of ...", "amount is above 0")
- how fresh the table must be
- which other table its keys must exist in

With more than 5 tables, group them by name prefix and ask which groups matter most. Take the answers as notes. Do
not turn them into checks yet.

Checks run after the load and only report bad records. When the user wants to keep them out of the destination, that
is a schema contract or a Pydantic model and not a check:
[data quality lifecycle](https://dlthub.com/docs/hub/data-quality/lifecycle.md).

## Next

Continue with (`define-data-quality-checks`). It gets the pipeline, the tables with their row counts, the baseline
report and the notes.
