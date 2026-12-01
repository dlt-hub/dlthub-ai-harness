# dlt Relation API reference

Reference: https://dlthub.com/docs/api_reference/dlt/dataset/relation#relation-objects
Dataset docs: https://dlthub.com/docs/general-usage/dataset-access/dataset.md

## Query priority for charts

For chart queries, prefer SQL — it's concise and readable for aggregations. Use ibis for complex joins or computed columns. Use the Relation API for simple discovery (row counts, column inspection, quick filters).

## Getting a dataset and table relations

Take the dataset from the pipeline that loaded the data. Import the pipeline when a module creates it, otherwise
create the same pipeline: the same name, destination and dataset name. It reads every schema of the pipeline from
the destination. More in the dataset docs, section "Access a dataset from another script, job or notebook".

```python
import dlt

pipeline = dlt.pipeline("<pipeline_name>", destination="<destination>", dataset_name="<dataset_name>")
dataset = pipeline.dataset()

# Get a Relation for a table
table = dataset["my_table"]
```

## Connecting to a standalone DuckDB file

If data exists in a `.duckdb` file and no pipeline is known, pass the file to `dlt.dataset()`. It loads only the
schema stored last: pass `schema="<schema name>"` when the file holds several.

```python
import dlt

dataset = dlt.dataset(dlt.destinations.duckdb("/absolute/path/to/data.duckdb"), "github_data")
dataset.row_counts().df()
```

## SQL queries (preferred for charts)

```python
dataset("SELECT * FROM orders WHERE amount > 100").df()
```

## ibis expressions (complex queries)

Use `table.to_ibis()` when you need joins, group-by, computed columns, or complex boolean filters:

```python
t = dataset["orders"].to_ibis()
expr = (
    t.filter(t.amount > 100)
    .group_by("category")
    .aggregate(total=t.amount.sum(), count=t.id.count())
    .order_by(ibis.desc("total"))
)
dataset(expr).df()  # execute ibis expression back through the dataset
```

Key ibis operations: `group_by/aggregate`, `filter`, `join`, `order_by(ibis.desc(...))`, `mutate`.

Ibis docs: https://ibis-project.org/reference/expression-tables

## Chainable query methods

All methods return a new `Relation` (immutable chaining):

```python
# Select columns
table.select("id", "name", "amount")

# Filter rows (column, operator, value)
table.where("status", "eq", "active")
table.where("amount", "gt", 100)
table.where("id", "in", [1, 2, 3])
# Operators: eq, ne, gt, lt, gte, lte, in, not_in

# Limit and ordering
table.limit(100)
table.head()                             # limit(5) by default
table.order_by("created_at")            # ascending by default
table.order_by("amount", "desc")

# Chain them together
table.select("id", "amount").where("amount", "gt", 100).order_by("amount", "desc").limit(10)
```

## Materializing results

Relations are lazy — they execute only when you materialize:

```python
table.df()                     # -> pandas DataFrame (or None if empty)
table.arrow()                  # -> PyArrow Table (or None if empty)
table.fetchall()               # -> list[tuple[...]]
table.fetchone()               # -> tuple[...] | None (first row)
```

## Row counts and schema inspection

```python
dataset.row_counts().df()          # DataFrame with row counts for all tables
table.columns                      # list of column names
table.columns_schema               # dlt column schema dict
```

## Relation limitations

No `count()` or `group_by()`: use `to_ibis()` or raw SQL for these. `max()` and `min()` work on one selected
column: `table.select("amount").max().fetchscalar()`.

## Joining parent/child tables (dlt nested data)

dlt creates child tables for nested data (e.g., `orders__items`). `join()` finds the join of a parent and a child
table from the schema. Pass `on` to join other tables, and `kind` for `left`, `right` or `full`:
```python
dataset["orders"].join("orders__items")                       # on _dlt_id / _dlt_parent_id
dataset["orders"].join("users", on="orders.user_id = users.id", kind="left")
```
The columns of the joined table get its name as a prefix (`orders__items__price`). With ibis, join on `_dlt_id` /
`_dlt_parent_id`:
```python
parent = dataset["orders"].to_ibis()
child = dataset["orders__items"].to_ibis()
joined = parent.join(child, parent._dlt_id == child._dlt_parent_id)
```
