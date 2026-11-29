---
name: migrate-existing-tables
description: "Use when dlt must load into Snowflake tables that another tool created and that already hold rows: replace another loader, take over or migrate existing tables, keep their column names and types, 'Non-nullable column _DLT_LOAD_ID cannot be added to non-empty table', for a takeover tested on a clone before the tables change. Not for the connection or a new dataset (setup-snowflake-destination)."
---

# Migrate existing tables to dlt

**Read first**: [loading data into existing tables not created by dlt](https://dlthub.com/docs/general-usage/destination-tables.md#loading-data-into-existing-tables-not-created-by-dlt).

dlt takes over tables that another loader wrote. The aim: the same table names, column names and types, so that
nothing that reads the tables has to change.

## Blockers

- **Test on a clone first** (step 2). Never run the first dlt load on the tables that people read: a name or a type
  that does not match adds columns to them.
- **The cutover needs a yes** (step 7). It changes tables that other people read.
- **One loader per table.** Ask who stops the other loader, and when, before the cutover.
- **Never read** a secrets file, `connections.toml` or a key file.

## 1. Read the tables and ask who reads them

For each table, the columns as Snowflake stores them and the grants:

```sql
SELECT column_name, data_type, is_nullable
FROM <DB>.INFORMATION_SCHEMA.COLUMNS
WHERE table_schema = '<SCHEMA>' AND table_name = '<TABLE>'
ORDER BY ordinal_position;
SHOW GRANTS ON TABLE <DB>.<SCHEMA>.<TABLE>;
```

Ask the user:
- which models, views and reports read the tables;
- how the other loader writes: append, replace, or update by a key;
- up to which point it loaded, and how it tracks that.

## 2. Clone into a test schema

```sql
CREATE SCHEMA <DB>.<SCHEMA>_DLT_TEST;
CREATE TABLE <DB>.<SCHEMA>_DLT_TEST.<TABLE> CLONE <DB>.<SCHEMA>.<TABLE>;
```

A clone copies no data. Point the dataset name of the pipeline at the test schema for steps 3 to 6, in the `dev`
profile.

## 3. Match the names

Compare the field names of the source with the column names of step 1:

| The table has | Naming convention |
|---|---|
| `CUSTOMER_ID` for the field `customer_id` or `CustomerId` | the default |
| `CUSTOMERID` for the field `CustomerID` | `sql_ci_v1`: it keeps the characters and ignores the case. The default would add the column `CUSTOMER_ID` and leave the old one empty |
| `"CustomerID"`, created with quotes | `sql_cs_v1` |

Set the convention for the pipeline in every profile:
[naming conventions](https://dlthub.com/docs/general-usage/naming-convention.md#case-sensitive-and-insensitive-destinations).

## 4. Match the types

dlt takes the type of a column from the first values. Where the column that exists has another type, the load does
not always fail. Give each such column a hint:

| The column in Snowflake | Without a hint | Hint |
|---|---|---|
| `FLOAT` | `bigint` while the values are whole, then a variant column for the first decimal | `double` |
| `VARCHAR` that holds timestamps | dlt detects a timestamp and writes it in another text format | `text` |
| `VARIANT` | flattened columns `<COLUMN>__<FIELD>` or child tables. The column itself stays empty | `json` |
| `NUMBER(38,0)`, `BOOLEAN` | `bigint` and `bool`, which fit | none |

## 5. Add the dlt columns

dlt adds `_dlt_load_id` and `_dlt_id` as `NOT NULL` columns, and Snowflake refuses that on a table with rows. Add
them yourself and fill them, so that the table looks like one that dlt created:

```sql
ALTER TABLE <T> ADD COLUMN _dlt_load_id VARCHAR, _dlt_id VARCHAR;
UPDATE <T> SET _dlt_load_id = '0000000000.000000', _dlt_id = UUID_STRING();
ALTER TABLE <T> MODIFY COLUMN _dlt_load_id SET NOT NULL, COLUMN _dlt_id SET NOT NULL;
```

A load id is a Unix timestamp stored as text, so `0000000000.000000` sorts before every real load. dlt also loads
when the two columns stay nullable and empty. Then `ORDER BY _dlt_load_id DESC` returns the old rows first, and a
model that keeps the latest row per key picks them.

## 6. Load into the clone and compare

Run the pipeline once on the test schema. Then:
- run the query of step 1 again. A new column means that a name (step 3) or a type (step 4) does not match;
- compare rows that both loaders loaded, column by column, for example with `MINUS` in both directions.

Decide where the first real load starts: set the initial value of the incremental cursor to the last value that the
other loader loaded, or load with `merge` on the primary key, so that an overlap does no harm.

Done when the load added no column and the compared rows are equal.

## 7. Cut over

**STOP**: show the user the comparison and the plan, and wait for a yes. Then, when the other loader has stopped:

- **dlt loads into the same tables**: add the dlt columns to them (step 5) and point the dataset name at their
  schema.
- **dlt loads into a new schema or database**: clone each table there with its rows, then add the dlt columns:

  ```sql
  CREATE OR REPLACE TABLE <NEW_DB>.<NEW_SCHEMA>.<TABLE> CLONE <DB>.<SCHEMA>.<TABLE> COPY GRANTS;
  ```

  With `COPY GRANTS` a new table takes the grants of its source, and a table that is replaced keeps its own.
  Without it only the owner keeps access.

Run the pipeline with the production profile, after a yes for that profile, and compare again as in step 6. Drop
the test schema when the user agrees.

## Handovers

- The connection, the naming of a new dataset, nested types → (`setup-snowflake-destination`).
- Variant columns or wrong types after the cutover → (`troubleshoot-pipeline-run`).
