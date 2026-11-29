# Evidence SQL

The SQL of `collect-snowflake-context`, by step. Replace the example names. Run each query on its own and read its
result before the next one.

The `ACCOUNT_USAGE` queries need `IMPORTED PRIVILEGES` on the `SNOWFLAKE` database, or the database roles
`SNOWFLAKE.GOVERNANCE_VIEWER` (`ACCESS_HISTORY`, `QUERY_HISTORY`) and `SNOWFLAKE.OBJECT_VIEWER` (`TABLES`, `COLUMNS`,
`OBJECT_DEPENDENCIES`). The views are about 45 minutes behind, `ACCESS_HISTORY` up to 3 hours.

## Which sources answer (step 2)

```sql
SELECT CURRENT_ROLE(), CURRENT_WAREHOUSE(), CURRENT_DATABASE();
SELECT SYSTEM$GET_GLOSSARY_TERM_LIST('', 'TERM');                           -- Business Ontology
SELECT MAX(query_start_time) FROM SNOWFLAKE.ACCOUNT_USAGE.ACCESS_HISTORY;   -- the query history
SELECT MAX(start_time) FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY;
```

- **Business Ontology** returns JSON with `terms`: `name`, `domain`, `description`, `formula`, `synonyms`, `status`.
  An error means that it is not enabled in the account.
- **Cortex Sense**: the `cortex_sense` tool in Cortex Code, or the function of step 3. `documents` that are missing
  or `null` mean that the account has no context for the query.
- **The query history**: `NULL` from `ACCESS_HISTORY` means that it is empty for this role or edition (it needs
  Enterprise edition). Then `QUERY_HISTORY` is the source, see "When a source is out".

## Look up a question or a term (step 3)

Filter the `terms` of Business Ontology by `name`, `synonyms` and `description`. Cortex Sense by SQL:

```sql
SELECT SYSTEM$CORTEX_AGENT_CORTEX_CONTEXT($${"request_structured": {
  "query": "Which share of CI minutes was waste last month?",
  "max_results": 10,
  "results_per_type": {"table_entity": 5, "qbe": 5, "ontology_node": 5}}}$$);
```

The result has `documents` (`table_entity`, `ontology_node`, `qbe`, `datamart`) and `corrections`.

## Existing copies (step 4)

The tables with the planned names, or with a term in their name or comment, in every database that the role can
see. Leave out the target schema, staging schemas, dlt system tables and nested tables:

```sql
SELECT table_catalog || '.' || table_schema || '.' || table_name AS fqn, row_count, comment, last_altered
FROM SNOWFLAKE.ACCOUNT_USAGE.TABLES
WHERE deleted IS NULL
  AND table_type = 'BASE TABLE'
  AND (table_name IN ('WORKFLOW_RUNS', 'JOBS')
       OR CONTAINS(LOWER(table_name), 'workflow')
       OR CONTAINS(LOWER(COALESCE(comment, '')), 'workflow'))
  AND NOT (table_catalog = 'ANALYTICS' AND table_schema = 'GITHUB_ACTIONS')   -- the target of the new pipeline
  AND table_schema NOT ILIKE '%\\_STAGING'
  AND table_name NOT ILIKE '\\_DLT%'
  AND NOT CONTAINS(table_name, '__');
```

The reads of the matches in the last 30 days, `SELECT` queries only:

```sql
SELECT o.value:objectName::STRING AS fqn,
       COUNT(DISTINCT ah.query_id) AS reads,
       COUNT(DISTINCT ah.user_name) AS users
FROM SNOWFLAKE.ACCOUNT_USAGE.ACCESS_HISTORY ah
JOIN SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY q
  ON q.query_id = ah.query_id AND q.query_type = 'SELECT',
LATERAL FLATTEN(ah.base_objects_accessed) o
WHERE ah.query_start_time >= DATEADD(day, -30, CURRENT_TIMESTAMP())
  AND o.value:objectName::STRING IN ('ANALYTICS.CI.WORKFLOW_RUNS', 'RAW.GITHUB.JOBS')
GROUP BY 1;
```

A copy only in the target schema is CLEAR: it is the table that the pipeline loads again.

## Usage evidence (step 5)

For one seed table, here `ANALYTICS.CI.WORKFLOW_RUNS`, over the last 60 days. The columns:

```sql
SELECT column_name, data_type, comment
FROM SNOWFLAKE.ACCOUNT_USAGE.COLUMNS
WHERE table_catalog = 'ANALYTICS' AND table_schema = 'CI' AND table_name = 'WORKFLOW_RUNS' AND deleted IS NULL
ORDER BY ordinal_position;
```

The queries that read the table. Run (a), (b) and (c) with the same CTE:

```sql
WITH a AS (
  SELECT ah.query_id, ah.user_name, ah.query_start_time, ah.base_objects_accessed
  FROM SNOWFLAKE.ACCOUNT_USAGE.ACCESS_HISTORY ah, LATERAL FLATTEN(ah.base_objects_accessed) o
  WHERE ah.query_start_time > DATEADD(day, -60, CURRENT_TIMESTAMP())
    AND o.value:objectName::STRING = 'ANALYTICS.CI.WORKFLOW_RUNS'
    AND ah.user_name <> CURRENT_USER()
)
-- (a) reads
SELECT COUNT(DISTINCT query_id) AS reads, COUNT(DISTINCT user_name) AS users, MAX(query_start_time) AS last_read FROM a;
-- (b) column reads
-- SELECT c.value:columnName::STRING AS column_name, COUNT(DISTINCT a.query_id) AS reads
-- FROM a, LATERAL FLATTEN(a.base_objects_accessed) o, LATERAL FLATTEN(o.value:columns) c
-- WHERE o.value:objectName::STRING = 'ANALYTICS.CI.WORKFLOW_RUNS' GROUP BY 1 ORDER BY 2 DESC;
-- (c) tables queried together: the join candidates
-- SELECT o2.value:objectName::STRING AS other, COUNT(DISTINCT a.query_id) AS queries
-- FROM a, LATERAL FLATTEN(a.base_objects_accessed) o2
-- WHERE o2.value:objectName::STRING <> 'ANALYTICS.CI.WORKFLOW_RUNS'
--   AND o2.value:objectDomain::STRING IN ('Table', 'View')
-- GROUP BY 1 ORDER BY 2 DESC LIMIT 10;
```

The most frequent query shapes, with one example text each. They become the example queries of the file:

```sql
WITH a AS (... the same CTE ...)
SELECT q.query_parameterized_hash, COUNT(*) AS runs, COUNT(DISTINCT q.user_name) AS users,
       ANY_VALUE(q.query_text) AS example, MAX(q.start_time) AS last_run
FROM a JOIN SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY q ON q.query_id = a.query_id
WHERE q.query_type = 'SELECT' AND q.execution_status = 'SUCCESS'
  AND q.query_text NOT ILIKE '%ACCOUNT_USAGE%' AND q.query_text NOT ILIKE '%INFORMATION_SCHEMA%'
GROUP BY 1 ORDER BY 2 DESC, 3 DESC LIMIT 12;
```

The views and other objects built on the table:

```sql
SELECT referencing_database || '.' || referencing_schema || '.' || referencing_object_name AS fqn,
       referencing_object_domain
FROM SNOWFLAKE.ACCOUNT_USAGE.OBJECT_DEPENDENCIES
WHERE referenced_database = 'ANALYTICS' AND referenced_schema = 'CI' AND referenced_object_name = 'WORKFLOW_RUNS';
```

## How to read the evidence

- **Filters**: a predicate in most of the query shapes, by several users.
- **Joins**: a table in "queried together" plus the `ON` clause in the example texts. A key that is joined to a
  column with another name is a trap: write both names.
- **Metrics**: the aggregates in the example texts, with the filters that they use.
- **Columns that people read**: the column reads. Name the columns that nobody reads only when the table has reads.
- Clean the example texts: drop comments and literal ids, keep the logic and the table names.
- The 12 top query shapes and the 10 top tables queried together are enough.

## When a source is out

- **`ACCESS_HISTORY` is empty** while `QUERY_HISTORY` has rows: find the queries by their text. It is less exact,
  because a name can match a comment or another table, and there are no column reads:

  ```sql
  SELECT query_parameterized_hash, COUNT(*) AS runs, COUNT(DISTINCT user_name) AS users,
         ANY_VALUE(query_text) AS example, MAX(start_time) AS last_run
  FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY
  WHERE start_time > DATEADD(day, -60, CURRENT_TIMESTAMP())
    AND query_type = 'SELECT' AND execution_status = 'SUCCESS'
    AND query_text ILIKE '%WORKFLOW_RUNS%'
    AND query_text NOT ILIKE '%ACCOUNT_USAGE%' AND query_text NOT ILIKE '%INFORMATION_SCHEMA%'
    AND user_name <> CURRENT_USER()
  GROUP BY 1 ORDER BY 2 DESC, 3 DESC LIMIT 12;
  ```

  The reads of a copy in step 4, one copy at a time:

  ```sql
  SELECT COUNT(*) AS reads, COUNT(DISTINCT user_name) AS users
  FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY
  WHERE start_time > DATEADD(day, -30, CURRENT_TIMESTAMP())
    AND query_type = 'SELECT' AND execution_status = 'SUCCESS'
    AND query_text ILIKE '%CI.WORKFLOW_RUNS%'
    AND user_name <> CURRENT_USER();
  ```

  Copies with the same schema and table name in two databases get one count together: say so.
- **No `ACCOUNT_USAGE` access**: use `<database>.INFORMATION_SCHEMA.TABLES` and `COLUMNS` of the databases that the
  role can see, for existing copies and for columns and comments. There is no usage.
- **No usage yet**, for new tables or inside the lag of the views: a table has only its columns and comments.
- Name in the Scope of the file which source was out.
