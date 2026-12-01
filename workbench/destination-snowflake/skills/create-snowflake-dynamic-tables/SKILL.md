---
name: create-snowflake-dynamic-tables
description: "Use when the CDM of a model should live in Snowflake as dynamic tables that refresh on their own: TARGET_LAG, incremental refresh, a model that stays fresh without a transformation job, or dynamic tables that must follow a changed model, for CREATE DYNAMIC TABLE statements from the CDM, created and validated. Not before the CDM exists or for semantic views (create-snowflake-semantic-view)."
argument-hint: "[cdm-name]"
---

# Translate the CDM into Snowflake dynamic tables

A **dynamic table** is the `SELECT` of a transformation, owned by Snowflake: Snowflake refreshes the table so that
it is never older than its **target lag**. This skill writes one dynamic table for each CDM entity.

**Read first**: [translation-rules.md](translation-rules.md) at step 2, and for the queries that refresh
incrementally https://docs.snowflake.com/en/user-guide/dynamic-tables/supported-queries.

**Inputs**, in `.dlthub/ontology/<cdm-name>/`, the same ones that `create-transformation` reads:
`<pipeline_name>.dbml` (the source columns and their concepts), `taxonomy.json` (the table mappings and natural
keys), `CDM.dbml` (the entities, keys and table notes) and `ontology.md` (the descriptions). When one is missing, run
the transformations skills first. The source tables must be loaded into Snowflake.

## Blockers

- **A dynamic table spends credits on its own**: a warehouse refresh at each lag interval, also when nobody reads
  the table. Never create one, or change its target lag or its warehouse, without the user's explicit yes.
- **One owner per table.** A dlt transformation and a dynamic table never write the same table.
- **Offer both and let the user choose.** A dlt transformation is refreshed by a job, runs on any destination and
  also on DuckDB on this machine. A dynamic table is refreshed by Snowflake and runs only there.

## 1. Agree on the target

Ask, one question at a time:
- the **schema**: the dataset of the CDM, `_name` in `taxonomy.json`;
- the **target lag**: how fresh the model must be, at least 60 seconds;
- the **warehouse** that runs the refreshes.

Check the privileges of the role: `CREATE DYNAMIC TABLE` on the schema, `SELECT` on every source table, and `USAGE`
on the database, the schema and the warehouse.

## 2. Translate each entity

Order the entities as `create-transformation` does: conformed dimensions, other dimensions, then facts. Write one
statement for each CDM table, by the rules of [translation-rules.md](translation-rules.md): the columns and their
comments, the mapping from the source, the keys, the history, the steps between source and entity, and time zones.

Set `REFRESH_MODE = INCREMENTAL` on every table. When Snowflake refuses a query for incremental refresh, the
creation fails and names the reason: rewrite the query, or use `FULL` and tell the user that each refresh then
processes all rows.

## 3. Confirm

Write all statements, in order, to `.dlthub/ontology/<cdm-name>/snowflake_dynamic_tables.sql`. It is the source of
truth: commit it.

**STOP**: show the user the tables, the target lag, the warehouse and the refresh mode, and say that the refreshes
spend credits for as long as the tables exist. Wait for an explicit yes.

## 4. Create

Run the file with the SQL tool of Cortex Code, or with the Snowflake CLI on the connection of the destination (ask
for its name):

```sh
snow sql -c <connection> -f .dlthub/ontology/<cdm-name>/snowflake_dynamic_tables.sql
```

Each table refreshes when it is created, and a refresh that fails makes the creation fail. An error shows at once.

## 5. Validate

- `SHOW DYNAMIC TABLES IN SCHEMA <schema>;`: `refresh_mode` is `INCREMENTAL`. When it is not, `refresh_mode_reason`
  says why.
- Compare row counts and a few keys with the source tables. When a dlt transformation writes the same entity
  elsewhere, compare the columns (name, position, type) and then every row in both directions:
  `SELECT * EXCLUDE (_DLT_LOAD_ID) FROM <dlt table> MINUS SELECT * FROM <dynamic table>`, and the reverse.
- `SELECT * FROM TABLE(INFORMATION_SCHEMA.DYNAMIC_TABLE_REFRESH_HISTORY(NAME => '<db>.<schema>.<table>'));` shows
  the refreshes.

Done when every difference is explained or fixed.

## 6. Keep in sync

Run this step when the CDM, the mappings or the ontology changed, also after a drift of the destination context.
Compare the file with the model, show every change, and after a yes run the changed statements again.
`CREATE OR REPLACE` rebuilds a table and refreshes it from scratch. `ALTER DYNAMIC TABLE <name> SET TARGET_LAG =
'<duration>'` changes the lag in place, and `ALTER DYNAMIC TABLE <name> SUSPEND` stops the refreshes.

## Handovers

- A semantic view on the dynamic tables → (`create-snowflake-semantic-view`).
- Why a refresh is slow or full, and the right lag and warehouse: in Cortex Code its bundled skills, in other agents
  (`delegate-to-cortex-code`).
