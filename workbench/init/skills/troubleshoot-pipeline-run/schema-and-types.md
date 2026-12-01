# Columns, types and table shape

Read this when the tables dlt created do not look as expected: a column is missing, a type or a hint does not apply,
variant columns `<column>__v_<type>` appear, a text column became a timestamp, there are too many nested tables or the
names changed. It also covers a load that fails because dlt adds a NOT NULL column to a table with rows, and switching a
resource between Python objects and Arrow.

Refs:
- Schema, data types and autodetectors: https://dlthub.com/docs/general-usage/schema.md
- Schema contracts: https://dlthub.com/docs/general-usage/schema-contracts.md

## A column is missing, or a type or hint change does not apply

- **All-NULL columns.** dlt does not create a column whose values are all NULL, because it cannot infer a type. The
  column appears once a non-NULL value arrives, or right away with a type hint:
  ```python
  @dlt.resource(columns={"amount": {"data_type": "decimal", "nullable": True}})
  ```
- **Existing columns never change.** A type or hint you add after the first load does not apply to a table that already
  exists. While developing, reload the data:
  - `dev_mode=True`
  - `refresh="drop_resources"` on `dlt.pipeline()` or `run()`
  - drop the resource ([failed-loads.md](failed-loads.md), step 6)
- **Removed or renamed fields.** A field removed from the source keeps its column, which stops getting data. A renamed
  field creates a new column.
- **Money.** Never use `float` for money or other precision-sensitive values: use `decimal`.

## A load fails adding a NOT NULL column

Most destinations cannot add a NOT NULL column to a table that already has rows, because the existing rows have no
value for it. DuckDB fails with `Adding columns with constraints not yet supported`. dlt adds such columns in these
cases:

| Column | Added when |
|---|---|
| `_dlt_load_id`, `_dlt_id` | a resource that loaded Arrow tables or DataFrames now yields Python objects (see the next section), or dlt loads into a table it did not create |
| `_dlt_parent_id` | dlt loads into a nested table it did not create |
| `_dlt_root_id` | a resource with nested tables switches to `merge`, or gets `root_key=True`, after its nested tables were created |
| your column with `nullable: False` | the column is new in a table that already has rows |

Fix it in one of these ways, and confirm with the user before you change destination tables:
1. **Reload the affected resources:** drop them ([failed-loads.md](failed-loads.md), step 6) or run once with
   `refresh="drop_resources"`. This deletes their data and resets their schema, so dlt creates the columns on empty
   tables.
2. **Keep the data: add the columns yourself.**
   - Add each column to the existing tables as a nullable column. dlt's columns are text.
   - Fill the existing rows.
   - For a `merge` resource, also drop its tables in the staging dataset (`<dataset>_staging`), because they keep the
     rows of the last load.
   - Then run again. dlt finds the columns in the destination and does not add them. If a load already failed, the
     next run loads the pending package.
3. **`_dlt_root_id` only:** if the nested tables are at most one level deep, disable root key propagation with
   `root_key=False` on the source.

Refs:
- Loading into tables dlt did not create: https://dlthub.com/docs/general-usage/destination-tables.md (section "Loading
  data into existing tables not created by dlt")
- Switching to merge, and the SQL to add `_dlt_root_id`: https://dlthub.com/docs/general-usage/merge-loading.md
  (section "Add the root key to existing tables")

## Switching between Python objects and Arrow

This covers changing a live resource from yielding Python objects (dicts) to Arrow tables or DataFrames, or back.
Changing a source's `backend` argument does the same, e.g. `python` ↔ `pyarrow` in verified sources, or `sqlalchemy` ↔
`pyarrow` / `pandas` / `connectorx` in `sql_database`. The two formats create different tables:

| | Python objects | Arrow tables, DataFrames |
|---|---|---|
| dlt columns | `_dlt_load_id` and `_dlt_id`, both NOT NULL | none by default |
| nested data | lists become child tables, dicts become flattened columns | per the Arrow types (in verified sources, see Maintenance & Troubleshooting) |
| column types | inferred from the values | taken from the Arrow schema |

Because dlt never alters existing columns, a switch on a pipeline that already loaded data leaves tables made for the
other format:
- **Arrow → Python**: dlt adds `_dlt_load_id` and `_dlt_id` as NOT NULL columns to tables that have rows, and the load
  fails (see the previous section). Nested data that went into columns now goes to child tables, so the old columns
  stop getting data.
- **Python → Arrow**: the existing `_dlt_load_id` and `_dlt_id` columns are NOT NULL, but Arrow rows bring no values
  for them. Enable both before you switch:
  ```toml
  [normalize.parquet_normalizer]
  add_dlt_load_id = true
  add_dlt_id = true
  ```
  `add_dlt_load_id` costs little. `add_dlt_id` rewrites every file in the normalize step. Without `_dlt_load_id`, rows
  cannot be traced to a load: neither `row-counts` nor the partial-load cleanup in
  [failed-loads.md](failed-loads.md) can find them.
- **Types can differ between the formats**, for example timestamp time zones and precision, or decimals. That creates
  variant columns or fails the load.

The cleanest switch reloads the resource (`refresh="drop_resources"` or drop it). Confirm with the user first, because
it reloads all the data. To keep the data, add the dlt columns yourself (previous section) and compare the new columns
with the old ones before you run the full load.
Ref: https://dlthub.com/docs/dlt-ecosystem/verified-sources/arrow-pandas.md (section "Add `_dlt_load_id` and `_dlt_id`
to your tables")

## Variant columns, wrong types, unexpected tables or column names

- **Variant columns `<column>__v_<type>`**, e.g. `id__v_text`: a value could not be coerced to the column's type, so
  dlt stored it in a variant column. The usual cause is a type that dlt took from the first values: a number column
  whose first values are whole becomes `bigint`, and the first `12.5` then goes to `amount__v_double`. Fix the type in
  the resource or with a column hint (`double` or `decimal` here). A hint does not change a column that exists: see
  the first section. To reject such data instead, use the contract `{"data_type": "freeze"}`.
- **A text column became a timestamp.** dlt detects text that looks like an ISO timestamp, and writes it in another
  format. Hint the column as `text`, or remove the detector for the whole source:
  `source.schema.remove_type_detection("iso_timestamp")`. Ref:
  https://dlthub.com/docs/general-usage/schema.md#data-type-autodetectors
- **Too many nested tables `<table>__<field>`**: dlt unnests nested lists into child tables and flattens nested dicts
  into `<field>__<subfield>` columns. Two ways to change this, and both can be used together:
  - reduce the nesting: set `max_table_nesting` on the resource (`0` keeps all nested data as JSON). A value set on the
    source is ignored when the resource is accessed as `source.resources[...]`, so set it on the resource;
  - keep one field in one column: hint the column as `{"data_type": "json"}`.
- **Renamed columns**: the default naming convention turns identifiers into `snake_case`.
  - `primary_key`, incremental cursors, `add_map` and `add_filter` use the **source** names.
  - The schema holds the normalized names.
  - Keys that collide after normalization are merged without a warning.
  - Ref: https://dlthub.com/docs/general-usage/naming-convention.md
