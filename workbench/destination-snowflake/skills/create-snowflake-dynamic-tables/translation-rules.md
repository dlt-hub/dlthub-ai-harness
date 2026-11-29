# Rules for the translation of a CDM entity into a dynamic table

Read this at step 2 of `create-snowflake-dynamic-tables`.

## The statement

```sql
CREATE OR REPLACE DYNAMIC TABLE ANALYTICS.SALES_MODEL.DIM_CUSTOMER (
  CUSTOMER_SK NUMBER COMMENT 'surrogate key',
  SOURCE_ID VARCHAR COMMENT 'the id in the source system',
  EMAIL VARCHAR COMMENT '<the description of the attribute in ontology.md>'
)
  TARGET_LAG = '15 minutes'
  WAREHOUSE = TRANSFORM_WH
  REFRESH_MODE = INCREMENTAL
  COMMENT = '<the description of the entity in ontology.md>; table_type:dimension; scd_type:1'
AS
SELECT
  HASH('crm', c.id) AS customer_sk,
  c.id::VARCHAR AS source_id,
  c.email
FROM ANALYTICS.CRM_RAW.CUSTOMERS AS c
QUALIFY ROW_NUMBER() OVER (PARTITION BY c.id ORDER BY c._dlt_load_id DESC) = 1;
```

## Rules

- **Columns**: the names and types of `CDM.dbml`, with the descriptions of `ontology.md` as comments. The column
  list must match the `SELECT`.
- **Mapping**: each CDM column comes from the source column that `<pipeline_name>.dbml` maps to its concept. Read
  the source tables by their full name, `<database>.<dataset>.<table>`. Leave out the `_dlt_*` columns unless the
  CDM names one.
- **Keys**: keep the key type of the model, `text` or `bigint`. A surrogate key is a hash of the source and its
  natural key from `taxonomy.json`: `HASH(...)` for `bigint`, `MD5(...)` for `text`. A fact computes its foreign
  keys with the same expression from its own source rows, so it does not read the dimension tables.
- **SCD type 1**: keep the latest row for each natural key, as the `QUALIFY` above does. A source that dlt loads
  with `merge` holds one row for each key already. **SCD type 2** comes from the pipeline: load the source with the
  `scd2` merge strategy of dlt and select its validity columns.
- **A step between source and entity**, for deduplication or for the nested tables of dlt: its own dynamic table
  with `TARGET_LAG = DOWNSTREAM`. It refreshes only when the entities that read it need fresh data.
- **Dates from timestamps**: dlt writes in a UTC session, and a dynamic table refreshes in the session time zone of
  its owner. A date from a `TIMESTAMP_LTZ` column then moves for the rows near midnight. Convert first:
  `CAST(CONVERT_TIMEZONE('UTC', started_at) AS DATE)`.
- **From a dlt transformation**: when a dlt transformation holds the mapping, its SQL is the source of truth.
  Translate it to Snowflake SQL, for example `DATE_DIFF` of DuckDB to `DATEDIFF`, and a filter on `ROW_NUMBER()` in
  a subquery to `QUALIFY`. List the columns instead of `SELECT *`, so that no `_dlt_*` column gets in, and cast each
  output to the type of the table that the transformation writes, for example `NUMBER(19,0)` for `bigint`.

## What keeps the refresh incremental

Not supported for incremental refresh:
- subqueries outside `FROM`, for example `WHERE EXISTS`;
- `MINUS`, `EXCEPT`, `INTERSECT` and `LIMIT`;
- outer joins on anything but equality;
- `LATERAL` joins other than `LATERAL FLATTEN`;
- `ANY_VALUE`, and `RANK`, `DENSE_RANK` or `PERCENT_RANK` over sliding frames.

A dynamic table refreshes the changes of its source tables. A source that dlt loads with `replace` changes
completely at each load, so every refresh after it processes everything. `append` and `merge` loads change only the
new rows. A small reference table that is loaded with `replace` and joined into every fact row, a price list for
example, changes every joined row too: suggest to load it with `merge` on its key.
